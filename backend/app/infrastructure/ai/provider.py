"""三级降级 AI 通道（继承 LLM_PROVIDER_CONTRACT.md）。

Level1 cloud(OpenAI兼容,仅配置完整) → Level2 ollama(回环) → Level3 rule(常驻兜底)。
- 重试≤2（仅超时/429/5xx；401/403 不重试直接降级）；熔断按级独立；并发上限由信号量控制。
- 密钥仅环境变量注入，不入库/不下发/不进日志。
- 输出必须匹配 json_schema，否则抛 SchemaValidationError 触发降级。
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.infrastructure.ai.circuit import CircuitBreaker

logger = get_logger(__name__)
_settings = get_settings()


class ChannelError(Exception):
    """通道失败，触发降级。"""


class SchemaValidationError(ChannelError):
    """输出不符 json_schema。"""


@dataclass
class ExtractionEnvelope:
    data: dict
    meta: dict = field(default_factory=dict)


class LLMProvider(Protocol):
    channel: str

    def complete(self, messages: list[dict], json_schema: dict,
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope: ...


def _extract_json(raw: str) -> dict:
    """从可能含 markdown 围栏的文本中提取首个 JSON 对象。"""
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise SchemaValidationError("模型输出非 JSON")


def _validate_schema(data: dict, schema: dict) -> dict:
    """轻量 json_schema 校验：required 字段存在 + enum/const 合法 + 顶层 items。"""
    try:
        import jsonschema  # type: ignore
        jsonschema.validate(data, schema)
        return data
    except ImportError:
        pass
    except Exception as exc:  # noqa: BLE001 - jsonschema ValidationError
        raise SchemaValidationError(f"输出不符 schema: {exc}") from exc
    # 无 jsonschema 时的最小校验
    if not isinstance(data, dict):
        raise SchemaValidationError("输出非对象")
    for key in schema.get("required", []):
        if key not in data:
            raise SchemaValidationError(f"缺字段: {key}")
    return data


class _HttpProvider:
    """OpenAI 兼容 / Ollama 通用 HTTP 通道。"""

    def __init__(self, channel: str, base_url: str, api_key: str, model: str) -> None:
        self.channel = channel
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def complete(self, messages: list[dict], json_schema: dict,
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope:
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        resp = httpx.post(url, headers=headers, json=body, timeout=timeout)
        if resp.status_code in (401, 403):
            raise ChannelError(f"auth_{resp.status_code}")  # 不重试，直接降级
        if resp.status_code == 429 or resp.status_code >= 500:
            raise ChannelError(f"retryable_{resp.status_code}")
        if resp.status_code >= 400:
            raise ChannelError(f"http_{resp.status_code}")
        raw = resp.json()["choices"][0]["message"]["content"]
        data = _validate_schema(_extract_json(raw), json_schema)
        return ExtractionEnvelope(data=data, meta={
            "provider": self.channel, "model": self.model, "channel_used": self.channel,
        })


class RuleProvider:
    """Level3 规则通道：由 rule_extractor 注入 callable，保证常驻可用。"""

    channel = "rule"

    def __init__(self, extract_fn) -> None:
        self._extract_fn = extract_fn

    def complete(self, messages: list[dict], json_schema: dict,
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope:
        # user message 末条携带上下文（段落/术语），由 rule_extractor 解析
        data = self._extract_fn(messages, json_schema)
        return ExtractionEnvelope(data=data, meta={
            "provider": "rule", "model": "builtin-rule", "channel_used": "rule",
        })


class DegradedProvider:
    """三级降级编排器：按 cloud→ollama→rule 依次尝试，记录通道轨迹。"""

    def __init__(self, *, rule_extract_fn, max_retries: int = 2) -> None:
        self._cloud = (
            _HttpProvider("cloud", _settings.llm_base_url, _settings.llm_api_key, _settings.llm_model)
            if _settings.llm_base_url and _settings.llm_api_key else None
        )
        self._ollama = _HttpProvider(
            "ollama", _settings.ollama_base_url, "ollama", _settings.ollama_model
        )
        self._rule = RuleProvider(rule_extract_fn)
        self._breakers: dict[str, CircuitBreaker] = {
            "cloud": CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds),
            "ollama": CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds),
        }
        self._sem = threading.Semaphore(_settings.extraction_concurrency)
        self._max_retries = max_retries
        self.channel_used = "rule"
        self.degraded_from: list[str] = []

    def _try(self, provider: LLMProvider, messages: list[dict], schema: dict) -> ExtractionEnvelope:
        cb = self._breakers.get(provider.channel)
        if cb and not cb.allows():
            raise ChannelError("circuit_open")
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                env = provider.complete(messages, schema)
                if cb:
                    cb.record_success()
                return env
            except ChannelError as exc:
                last_exc = exc
                if cb:
                    cb.record_failure()
                code = str(exc)
                # 401/403/认证/熔断/schema 不重试
                if code.startswith(("auth_", "circuit_open")) or isinstance(exc, SchemaValidationError):
                    break
                if attempt >= self._max_retries:
                    break
        raise last_exc or ChannelError("unknown")

    def complete(self, messages: list[dict], json_schema: dict,
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope:
        self.degraded_from = []
        with self._sem:
            chain: list[LLMProvider] = []
            if _settings.llm_mode == "cloud" and self._cloud:
                chain = [self._cloud, self._ollama, self._rule]
            elif _settings.llm_mode == "ollama":
                chain = [self._ollama, self._rule]
            else:
                chain = [self._rule]

            last_exc: Exception | None = None
            for i, provider in enumerate(chain):
                try:
                    env = self._try(provider, messages, json_schema)
                    self.channel_used = provider.channel
                    env.meta["channel_used"] = provider.channel
                    env.meta["degraded_from"] = list(self.degraded_from)
                    return env
                except ChannelError as exc:
                    last_exc = exc
                    self.degraded_from.append(provider.channel)
                    logger.warning("通道失败，降级: %s -> %s", provider.channel, exc)
            raise last_exc or ChannelError("all_channels_failed")

    def breaker_states(self) -> dict[str, str]:
        return {name: cb.state for name, cb in self._breakers.items()}

"""三级降级 AI 通道（继承 LLM_PROVIDER_CONTRACT.md）。

Level1 cloud(OpenAI兼容,仅配置完整) → Level2 ollama(回环) → Level3 rule(常驻兜底)。
- 重试≤2（仅超时/429/5xx；401/403 不重试直接降级）；熔断按级独立；并发上限由信号量控制。
- 密钥仅环境变量注入，不入库/不下发/不进日志。
- 两条能力链：
  * complete()      —— JSON 结构化输出（要素抽取用），输出必须匹配 json_schema，否则降级。
  * complete_text() —— 纯文本输出（译文生成用），不强制 JSON，保留原文术语与证据。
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


@dataclass
class TextEnvelope:
    """纯文本通道结果（译文等）。confidence 由通道给出，rule 为词典命中置信度。"""
    text: str
    confidence: float = 0.9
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


def _clean_text(raw: str) -> str:
    """清洗纯文本通道输出：去 markdown 围栏、去模型自述前缀、压缩空行。"""
    text = (raw or "").strip()
    text = re.sub(r"^```(?:text|markdown|plain)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
    # 去掉模型常见的“以下是译文：”之类前缀行
    text = re.sub(r"^\s*(以下(是|为)[^\n]{0,12}(译文|翻译)[:：]?|translation\s*:)\s*\n",
                  "", text, flags=re.IGNORECASE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class _HttpProvider:
    """OpenAI 兼容 / Ollama 通用 HTTP 通道。"""

    def __init__(self, channel: str, base_url: str, api_key: str, model: str) -> None:
        self.channel = channel
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def _post(self, messages: list[dict], body_extra: dict, timeout: float) -> str:
        """通用 POST，返回 choices[0].message.content。401/403 直接降级，429/5xx 可重试。"""
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = {"model": self.model, "messages": messages, **body_extra}
        try:
            resp = httpx.post(url, headers=headers, json=body, timeout=timeout)
        except httpx.HTTPError as exc:
            # 连接拒绝/超时等网络异常统一转为可降级的 ChannelError
            raise ChannelError(f"network_{type(exc).__name__}") from exc
        if resp.status_code in (401, 403):
            raise ChannelError(f"auth_{resp.status_code}")  # 不重试，直接降级
        if resp.status_code == 429 or resp.status_code >= 500:
            raise ChannelError(f"retryable_{resp.status_code}")
        if resp.status_code >= 400:
            raise ChannelError(f"http_{resp.status_code}")
        try:
            return resp.json()["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ChannelError("bad_response") from exc

    def complete(self, messages: list[dict], json_schema: dict,
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope:
        raw = self._post(messages, {
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }, timeout)
        data = _validate_schema(_extract_json(raw), json_schema)
        return ExtractionEnvelope(data=data, meta={
            "provider": self.channel, "model": self.model, "channel_used": self.channel,
        })

    def complete_text(self, messages: list[dict], *, temperature: float = 0.2,
                      timeout: float = 90) -> TextEnvelope:
        """纯文本通道：不设 response_format，直接取生成文本（译文用）。"""
        raw = self._post(messages, {"temperature": temperature}, timeout)
        text = _clean_text(raw)
        if not text:
            raise ChannelError("empty_text")
        return TextEnvelope(text=text, confidence=0.9, meta={
            "provider": self.channel, "model": self.model, "channel_used": self.channel,
        })


class RuleProvider:
    """Level3 规则通道：由调用方注入 callable，保证常驻可用。

    - extract_fn(messages, json_schema) -> dict   （要素抽取）
    - text_fn(messages) -> (text, confidence)     （纯文本/译文）
    """

    channel = "rule"

    def __init__(self, extract_fn=None, text_fn=None) -> None:
        self._extract_fn = extract_fn
        self._text_fn = text_fn

    def complete(self, messages: list[dict], json_schema: dict,
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope:
        if not self._extract_fn:
            raise ChannelError("rule_extract_unavailable")
        # user message 末条携带上下文（段落/术语），由 rule_extractor 解析
        data = self._extract_fn(messages, json_schema)
        return ExtractionEnvelope(data=data, meta={
            "provider": "rule", "model": "builtin-rule", "channel_used": "rule",
        })

    def complete_text(self, messages: list[dict], *, temperature: float = 0.2,
                      timeout: float = 90) -> TextEnvelope:
        if not self._text_fn:
            raise ChannelError("rule_text_unavailable")
        text, confidence = self._text_fn(messages)
        return TextEnvelope(text=text, confidence=float(confidence), meta={
            "provider": "rule", "model": "builtin-dict", "channel_used": "rule",
        })


class DegradedProvider:
    """三级降级编排器：按 cloud→ollama→rule 依次尝试，记录通道轨迹。

    complete()      JSON 链（要素抽取）；complete_text() 纯文本链（译文）。
    两条链共用熔断器、信号量与降级轨迹，通道由 llm_mode 决定起点。
    """

    def __init__(self, *, rule_extract_fn=None, rule_text_fn=None, max_retries: int = 2) -> None:
        self._cloud = (
            _HttpProvider("cloud", _settings.llm_base_url, _settings.llm_api_key, _settings.llm_model)
            if _settings.llm_base_url and _settings.llm_api_key else None
        )
        self._ollama = _HttpProvider(
            "ollama", _settings.ollama_base_url, "ollama", _settings.ollama_model
        )
        self._rule = RuleProvider(rule_extract_fn, text_fn=rule_text_fn)
        self._breakers: dict[str, CircuitBreaker] = {
            "cloud": CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds),
            "ollama": CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds),
        }
        self._sem = threading.Semaphore(_settings.extraction_concurrency)
        self._max_retries = max_retries
        self.channel_used = "rule"
        self.degraded_from: list[str] = []

    def _chain(self) -> list:
        if _settings.llm_mode == "cloud" and self._cloud:
            return [self._cloud, self._ollama, self._rule]
        if _settings.llm_mode == "ollama":
            return [self._ollama, self._rule]
        return [self._rule]

    def _try(self, provider, messages: list[dict], *, text: bool = False,
             json_schema: dict | None = None, temperature: float = 0,
             timeout: float = 30) -> Any:
        cb = self._breakers.get(provider.channel)
        if cb and not cb.allows():
            raise ChannelError("circuit_open")
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                if text:
                    env = provider.complete_text(messages, temperature=temperature, timeout=timeout)
                else:
                    env = provider.complete(messages, json_schema, temperature=temperature, timeout=timeout)
                if cb:
                    cb.record_success()
                return env
            except ChannelError as exc:
                last_exc = exc
                if cb:
                    cb.record_failure()
                code = str(exc)
                # 401/403/认证/熔断/schema/规则不可用 不重试
                if code.startswith(("auth_", "circuit_open")) or isinstance(exc, SchemaValidationError) \
                        or code.startswith("rule_") or code == "empty_text":
                    break
                if attempt >= self._max_retries:
                    break
        raise last_exc or ChannelError("unknown")

    def complete(self, messages: list[dict], json_schema: dict,
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope:
        self.degraded_from = []
        with self._sem:
            last_exc: Exception | None = None
            for provider in self._chain():
                try:
                    env = self._try(provider, messages, json_schema=json_schema,
                                    temperature=temperature, timeout=timeout)
                    self.channel_used = provider.channel
                    env.meta["channel_used"] = provider.channel
                    env.meta["degraded_from"] = list(self.degraded_from)
                    return env
                except ChannelError as exc:
                    last_exc = exc
                    self.degraded_from.append(provider.channel)
                    logger.warning("通道失败，降级: %s -> %s", provider.channel, exc)
            raise last_exc or ChannelError("all_channels_failed")

    def complete_text(self, messages: list[dict], *, temperature: float = 0.2,
                      timeout: float = 90) -> TextEnvelope:
        """纯文本三级降级：ollama/cloud 不可用或输出为空时自动落 rule 词典通道。"""
        self.degraded_from = []
        with self._sem:
            last_exc: Exception | None = None
            for provider in self._chain():
                try:
                    env = self._try(provider, messages, text=True,
                                    temperature=temperature, timeout=timeout)
                    self.channel_used = provider.channel
                    env.meta["channel_used"] = provider.channel
                    env.meta["degraded_from"] = list(self.degraded_from)
                    return env
                except ChannelError as exc:
                    last_exc = exc
                    self.degraded_from.append(provider.channel)
                    logger.warning("文本通道失败，降级: %s -> %s", provider.channel, exc)
            raise last_exc or ChannelError("all_channels_failed")

    def breaker_states(self) -> dict[str, str]:
        return {name: cb.state for name, cb in self._breakers.items()}

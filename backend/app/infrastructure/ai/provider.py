"""三级降级 AI 通道（继承 LLM_PROVIDER_CONTRACT.md）。

Level1 cloud(OpenAI兼容,仅配置完整) → Level2 ollama(回环) → Level3 rule(常驻兜底)。
- 重试≤2（仅超时/429/5xx；401/403 不重试直接降级）；熔断按级独立；并发上限由信号量控制。
- 密钥仅环境变量注入，不入库/不下发/不进日志。
- 两条能力链：
  * complete()      —— JSON 结构化输出（要素抽取用），输出必须匹配 json_schema，否则降级。
  * complete_text() —— 纯文本输出（译文生成用），不强制 JSON，保留原文术语与证据。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
import threading  # 引入 threading：提供本模块所需的基础能力
from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力
from typing import Any, Protocol  # 引入 typing：提供本模块所需的基础能力

import httpx  # 引入 httpx：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.logging import get_logger  # 引入 app.core.logging：提供本模块所需的基础能力
from app.infrastructure.ai.circuit import CircuitBreaker  # 引入 app.infrastructure.ai.circuit：提供本模块所需的基础能力

logger = get_logger(__name__) # 初始化模块日志器，用于运行留痕与故障追踪
_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）


class ChannelError(Exception):  # 定义类 ChannelError：承载领域数据结构与行为
    """通道失败，触发降级。"""


class SchemaValidationError(ChannelError):  # 定义类 SchemaValidationError：承载领域数据结构与行为
    """输出不符 json_schema。"""


@dataclass # 按业务契约完成当前步骤处理
class ExtractionEnvelope:  # 定义类 ExtractionEnvelope：承载领域数据结构与行为
    data: dict # 字段 data，定义数据结构契约
    meta: dict = field(default_factory=dict) # 接口入参 meta，由调用方按契约传入


@dataclass # 按业务契约完成当前步骤处理
class TextEnvelope:  # 定义类 TextEnvelope：承载领域数据结构与行为
    """纯文本通道结果（译文等）。confidence 由通道给出，rule 为词典命中置信度。"""
    text: str # 字段 text，定义数据结构契约
    confidence: float = 0.9  # 设定 置信度：置信度
    meta: dict = field(default_factory=dict) # 接口入参 meta，由调用方按契约传入


class LLMProvider(Protocol):  # 定义类 LLMProvider：承载领域数据结构与行为
    channel: str # 字段 channel，定义数据结构契约

    def complete(self, messages: list[dict], json_schema: dict, # 调用 complete：执行对应业务步骤
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope: ... # 接口入参 temperature，由调用方按契约传入


def _extract_json(raw: str) -> dict: # 调用 _extract_json：执行对应业务步骤
    """从可能含 markdown 围栏的文本中提取首个 JSON 对象。"""
    text = raw.strip() # 调用 strip：执行对应业务步骤
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip() # 调用 strip：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return json.loads(text) # 调用 loads：解析 JSON 文本为对象
    except json.JSONDecodeError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        m = re.search(r"\{.*\}", text, re.S) # 调用 search：执行对应业务步骤
        if m:  # 条件判定：m:，命中后进入对应处理分支
            return json.loads(m.group(0)) # 调用 group：执行对应业务步骤
        raise SchemaValidationError("模型输出非 JSON")  # 抛出异常：JSON 编解码，中止当前流程并向上层传播


def _validate_schema(data: dict, schema: dict) -> dict:  # 定义 _validate_schema：数据结构定义
    """轻量 json_schema 校验：required 字段存在 + enum/const 合法 + 顶层 items。"""
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        import jsonschema  # type: ignore
        jsonschema.validate(data, schema)  # 执行调用：数据结构定义
        return data # 返回当前计算或渲染结果
    except ImportError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        pass  # 处理pass
    except Exception as exc:  # noqa: BLE001 - jsonschema ValidationError
        raise SchemaValidationError(f"输出不符 schema: {exc}") from exc  # 抛出异常：数据结构定义，中止当前流程并向上层传播
    # 无 jsonschema 时的最小校验
    if not isinstance(data, dict):
        raise SchemaValidationError("输出非对象")  # 抛出异常：SchemaValidationError("输出非对象")，中止当前流程并向上层传播
    for key in schema.get("required", []):  # 遍历处理：数据结构定义，逐项执行下方逻辑
        if key not in data:  # 条件判定：key not in data:，命中后进入对应处理分支
            raise SchemaValidationError(f"缺字段: {key}")  # 抛出异常：SchemaValidationError(f"缺字段: {key}")，中止当前流程并向上层传播
    return data # 返回当前计算或渲染结果


def _clean_text(raw: str) -> str: # 调用 _clean_text：执行对应业务步骤
    """清洗纯文本通道输出：去 markdown 围栏、去模型自述前缀、压缩空行。"""
    text = (raw or "").strip() # 调用 strip：执行对应业务步骤
    text = re.sub(r"^```(?:text|markdown|plain)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip() # 调用 strip：执行对应业务步骤
    # 去掉模型常见的“以下是译文：”之类前缀行
    text = re.sub(r"^\s*(以下(是|为)[^\n]{0,12}(译文|翻译)[:：]?|translation\s*:)\s*\n",
                  "", text, flags=re.IGNORECASE) # 传入 "", text, flags 参数
    return re.sub(r"\n{3,}", "\n\n", text).strip() # 调用 strip：执行对应业务步骤


class _HttpProvider:  # 定义类 _HttpProvider：承载领域数据结构与行为
    """OpenAI 兼容 / Ollama 通用 HTTP 通道。"""

    def __init__(self, channel: str, base_url: str, api_key: str, model: str) -> None:  # 定义 __init__：模型
        self.channel = channel # 传入 self.channel 参数
        self.base_url = base_url.rstrip("/") # 调用 rstrip：执行对应业务步骤
        if channel == "ollama" and not self.base_url.endswith("/v1"):  # Ollama OpenAI 兼容端点需 /v1 前缀
            self.base_url += "/v1"  # 自动补齐，避免 404 触发熔断
        self.api_key = api_key # 传入 self.api_key 参数
        self.model = model  # 接收模型入参，供本步骤按该维度处理

    def _post(self, messages: list[dict], body_extra: dict, timeout: float) -> str: # 调用 _post：执行对应业务步骤
        """通用 POST，返回 choices[0].message.content。401/403 直接降级，429/5xx 可重试。"""
        url = f"{self.base_url}/chat/completions" # 设定 url：保存当前步骤处理结果
        headers = {"Content-Type": "application/json"}  # 设定 请求头：请求头
        if self.api_key:  # 条件判定：self.api_key:，命中后进入对应处理分支
            headers["Authorization"] = f"Bearer {self.api_key}"  # 设定 请求头：请求头
        body = {"model": self.model, "messages": messages, **body_extra}  # 设定 请求体：模型
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            resp = httpx.post(url, headers=headers, json=body, timeout=timeout)  # 设定 resp：请求头、请求体
        except httpx.HTTPError as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            # 连接拒绝/超时等网络异常统一转为可降级的 ChannelError
            raise ChannelError(f"network_{type(exc).__name__}") from exc
        if resp.status_code in (401, 403):  # 条件判定：resp.status_code in (401, 403):，命中后进入对应处理分支
            raise ChannelError(f"auth_{resp.status_code}")  # 不重试，直接降级
        if resp.status_code == 429 or resp.status_code >= 500:  # 条件判定：resp.status_code == 429 or resp.status_code >，命中后进入对应处理分支
            raise ChannelError(f"retryable_{resp.status_code}")  # 抛出异常：ChannelError(f"retryable_{resp.status_code}")，中止当前流程并向上层传播
        if resp.status_code >= 400:  # 条件判定：resp.status_code >= 400:，命中后进入对应处理分支
            raise ChannelError(f"http_{resp.status_code}")  # 抛出异常：ChannelError(f"http_{resp.status_code}")，中止当前流程并向上层传播
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            return resp.json()["choices"][0]["message"]["content"] or "" # 调用 json：执行对应业务步骤
        except (KeyError, IndexError, TypeError) as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            raise ChannelError("bad_response") from exc  # 抛出异常：ChannelError("bad_response") from exc，中止当前流程并向上层传播

    def complete(self, messages: list[dict], json_schema: dict, # 调用 complete：执行对应业务步骤
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope: # 接口入参 temperature，由调用方按契约传入
        raw = self._post(messages, { # 调用 _post：执行对应业务步骤
            "temperature": temperature, # 映射 temperature → temperature，用于筛选与中文展示
            "response_format": {"type": "json_object"}, # 映射 response_format → {"type": "json_object"}，用于筛选与中文展示
        }, timeout) # 按业务契约完成当前步骤处理
        data = _validate_schema(_extract_json(raw), json_schema) # 调用 _extract_json：执行对应业务步骤
        return ExtractionEnvelope(data=data, meta={ # 调用 ExtractionEnvelope：执行对应业务步骤
            "provider": self.channel, "model": self.model, "channel_used": self.channel,  # 处理模型
        })

    def complete_text(self, messages: list[dict], *, temperature: float = 0.2, # 调用 complete_text：执行对应业务步骤
                      timeout: float = 90) -> TextEnvelope: # 接口入参 timeout，由调用方按契约传入
        """纯文本通道：不设 response_format，直接取生成文本（译文用）。"""
        raw = self._post(messages, {"temperature": temperature}, timeout) # 调用 _post：执行对应业务步骤
        text = _clean_text(raw) # 调用 _clean_text：执行对应业务步骤
        if not text:  # 条件判定：not text:，命中后进入对应处理分支
            raise ChannelError("empty_text")  # 抛出异常：ChannelError("empty_text")，中止当前流程并向上层传播
        return TextEnvelope(text=text, confidence=0.9, meta={  # 返回置信度，作为本步骤输出
            "provider": self.channel, "model": self.model, "channel_used": self.channel,  # 处理模型
        })


class RuleProvider:  # 定义类 RuleProvider：承载领域数据结构与行为
    """Level3 规则通道：由调用方注入 callable，保证常驻可用。

    - extract_fn(messages, json_schema) -> dict   （要素抽取）
    - text_fn(messages) -> (text, confidence)     （纯文本/译文）
    """

    channel = "rule"  # 设定 channel：规则通道

    def __init__(self, extract_fn=None, text_fn=None) -> None: # 调用 __init__：执行对应业务步骤
        self._extract_fn = extract_fn # 传入或设定 对应字段：按业务契约赋值
        self._text_fn = text_fn # 传入 self._text_fn 参数

    def complete(self, messages: list[dict], json_schema: dict, # 调用 complete：执行对应业务步骤
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope: # 接口入参 temperature，由调用方按契约传入
        if not self._extract_fn:  # 条件判定：not self._extract_fn:，命中后进入对应处理分支
            raise ChannelError("rule_extract_unavailable")  # 抛出异常：ChannelError("rule_extract_unavailable")，中止当前流程并向上层传播
        # user message 末条携带上下文（段落/术语），由 rule_extractor 解析
        data = self._extract_fn(messages, json_schema)
        return ExtractionEnvelope(data=data, meta={ # 调用 ExtractionEnvelope：执行对应业务步骤
            "provider": "rule", "model": "builtin-rule", "channel_used": "rule",  # 处理模型、规则通道
        })

    def complete_text(self, messages: list[dict], *, temperature: float = 0.2, # 调用 complete_text：执行对应业务步骤
                      timeout: float = 90) -> TextEnvelope: # 接口入参 timeout，由调用方按契约传入
        if not self._text_fn:  # 条件判定：not self._text_fn:，命中后进入对应处理分支
            raise ChannelError("rule_text_unavailable")  # 抛出异常：ChannelError("rule_text_unavailable")，中止当前流程并向上层传播
        text, confidence = self._text_fn(messages)  # 设定 置信度：置信度
        return TextEnvelope(text=text, confidence=float(confidence), meta={  # 返回置信度，作为本步骤输出
            "provider": "rule", "model": "builtin-dict", "channel_used": "rule",  # 处理模型、规则通道
        })


class DegradedProvider:  # 定义类 DegradedProvider：承载领域数据结构与行为
    """三级降级编排器：按 cloud→ollama→rule 依次尝试，记录通道轨迹。

    complete()      JSON 链（要素抽取）；complete_text() 纯文本链（译文）。
    两条链共用熔断器、信号量与降级轨迹，通道由 llm_mode 决定起点。
    """

    def __init__(self, *, rule_extract_fn=None, rule_text_fn=None, max_retries: int = 2) -> None: # 调用 __init__：执行对应业务步骤
        self._cloud = ( # 传入 self._cloud 参数
            _HttpProvider("cloud", _settings.llm_base_url, _settings.llm_api_key, _settings.llm_model) # 调用 _HttpProvider：执行对应业务步骤
            if _settings.llm_base_url and _settings.llm_api_key else None  # 条件判定：_settings.llm_base_url and _settings.llm_api_，命中后进入对应处理分支
        )
        self._ollama = _HttpProvider( # 调用 _HttpProvider：执行对应业务步骤
            "ollama", _settings.ollama_base_url, "ollama", _settings.ollama_model # 按业务契约完成当前步骤处理
        )
        self._rule = RuleProvider(rule_extract_fn, text_fn=rule_text_fn) # 调用 RuleProvider：执行对应业务步骤
        self._breakers: dict[str, CircuitBreaker] = { # 传入或设定 对应字段：按业务契约赋值
            "cloud": CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds), # 映射 cloud → CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds)，用于筛选与中文展示
            "ollama": CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds), # 映射 ollama → CircuitBreaker(_settings.circuit_failure_threshold, _settings.circuit_cooldown_seconds)，用于筛选与中文展示
        }
        self._sem = threading.Semaphore(_settings.extraction_concurrency) # 调用 Semaphore：执行对应业务步骤
        self._max_retries = max_retries # 传入或设定 对应字段：按业务契约赋值
        self.channel_used = "rule" # 传入或设定 对应字段：规则通道
        self.degraded_from: list[str] = [] # 传入或设定 对应字段：按业务契约赋值

    def _chain(self) -> list: # 调用 _chain：执行对应业务步骤
        if _settings.llm_mode == "cloud" and self._cloud:  # 条件判定：_settings.llm_mode == "cloud" and self._cloud，命中后进入对应处理分支
            return [self._cloud, self._ollama, self._rule] # 返回当前计算或渲染结果
        if _settings.llm_mode == "ollama":  # 条件判定：_settings.llm_mode == "ollama":，命中后进入对应处理分支
            return [self._ollama, self._rule] # 返回当前计算或渲染结果
        return [self._rule] # 返回当前计算或渲染结果

    def _try(self, provider, messages: list[dict], *, text: bool = False, # 调用 _try：执行对应业务步骤
             json_schema: dict | None = None, temperature: float = 0, # 接口入参 json_schema，由调用方按契约传入
             timeout: float = 30) -> Any: # 接口入参 timeout，由调用方按契约传入
        cb = self._breakers.get(provider.channel) # 调用 get：按键读取字段值
        if cb and not cb.allows():  # 条件判定：cb and not cb.allows():，命中后进入对应处理分支
            raise ChannelError("circuit_open")  # 抛出异常：ChannelError("circuit_open")，中止当前流程并向上层传播
        last_exc: Exception | None = None # 接口入参 last_exc，由调用方按契约传入
        for attempt in range(self._max_retries + 1):  # 遍历处理：attempt in range(self._max_retries + 1):，逐项执行下方逻辑
            try:  # 进入异常保护块，捕获下游依赖或数据异常
                if text:  # 条件判定：text:，命中后进入对应处理分支
                    env = provider.complete_text(messages, temperature=temperature, timeout=timeout) # 调用 complete_text：执行对应业务步骤
                else:  # 兜底分支：上述条件均未命中时执行
                    env = provider.complete(messages, json_schema, temperature=temperature, timeout=timeout) # 调用 complete：执行对应业务步骤
                if cb:  # 条件判定：cb:，命中后进入对应处理分支
                    cb.record_success() # 调用 record_success：执行对应业务步骤
                return env # 返回当前计算或渲染结果
            except ChannelError as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                last_exc = exc # 设定 last_exc：保存当前步骤处理结果
                if cb:  # 条件判定：cb:，命中后进入对应处理分支
                    cb.record_failure() # 调用 record_failure：执行对应业务步骤
                code = str(exc)  # 设定 编码：编码
                # 401/403/认证/熔断/schema/规则不可用 不重试
                if code.startswith(("auth_", "circuit_open")) or isinstance(exc, SchemaValidationError) \
                        or code.startswith("rule_") or code == "empty_text":  # 设定 编码：编码
                    break  # 处理break
                if attempt >= self._max_retries:  # 条件判定：attempt >= self._max_retries:，命中后进入对应处理分支
                    break  # 处理break
        raise last_exc or ChannelError("unknown")  # 抛出异常：last_exc or ChannelError("unknown")，中止当前流程并向上层传播

    def complete(self, messages: list[dict], json_schema: dict, # 调用 complete：执行对应业务步骤
                 temperature: float = 0, timeout: float = 30) -> ExtractionEnvelope: # 接口入参 temperature，由调用方按契约传入
        self.degraded_from = [] # 传入或设定 对应字段：按业务契约赋值
        with self._sem:  # 上下文管理：自动获取并释放资源
            last_exc: Exception | None = None # 接口入参 last_exc，由调用方按契约传入
            for provider in self._chain():  # 遍历处理：provider in self._chain():，逐项执行下方逻辑
                try:  # 进入异常保护块，捕获下游依赖或数据异常
                    env = self._try(provider, messages, json_schema=json_schema, # 调用 _try：执行对应业务步骤
                                    temperature=temperature, timeout=timeout) # 设定 temperature：保存当前步骤处理结果
                    self.channel_used = provider.channel # 传入或设定 对应字段：按业务契约赋值
                    env.meta["channel_used"] = provider.channel # 传入或设定 对应字段：按业务契约赋值
                    env.meta["degraded_from"] = list(self.degraded_from) # 调用 list：执行对应业务步骤
                    return env # 返回当前计算或渲染结果
                except ChannelError as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                    last_exc = exc # 设定 last_exc：保存当前步骤处理结果
                    self.degraded_from.append(provider.channel) # 调用 append：追加条目到集合
                    logger.warning("通道失败，降级: %s -> %s", provider.channel, exc) # 调用 warning：执行对应业务步骤
            raise last_exc or ChannelError("all_channels_failed")  # 抛出异常：last_exc or ChannelError("all_channels_failed")，中止当前流程并向上层传播

    def complete_text(self, messages: list[dict], *, temperature: float = 0.2, # 调用 complete_text：执行对应业务步骤
                      timeout: float = 90) -> TextEnvelope: # 接口入参 timeout，由调用方按契约传入
        """纯文本三级降级：ollama/cloud 不可用或输出为空时自动落 rule 词典通道。"""
        self.degraded_from = [] # 传入或设定 对应字段：按业务契约赋值
        with self._sem:  # 上下文管理：自动获取并释放资源
            last_exc: Exception | None = None # 接口入参 last_exc，由调用方按契约传入
            for provider in self._chain():  # 遍历处理：provider in self._chain():，逐项执行下方逻辑
                try:  # 进入异常保护块，捕获下游依赖或数据异常
                    env = self._try(provider, messages, text=True, # 调用 _try：执行对应业务步骤
                                    temperature=temperature, timeout=timeout) # 设定 temperature：保存当前步骤处理结果
                    self.channel_used = provider.channel # 传入或设定 对应字段：按业务契约赋值
                    env.meta["channel_used"] = provider.channel # 传入或设定 对应字段：按业务契约赋值
                    env.meta["degraded_from"] = list(self.degraded_from) # 调用 list：执行对应业务步骤
                    return env # 返回当前计算或渲染结果
                except ChannelError as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                    last_exc = exc # 设定 last_exc：保存当前步骤处理结果
                    self.degraded_from.append(provider.channel) # 调用 append：追加条目到集合
                    logger.warning("文本通道失败，降级: %s -> %s", provider.channel, exc) # 调用 warning：执行对应业务步骤
            raise last_exc or ChannelError("all_channels_failed")  # 抛出异常：last_exc or ChannelError("all_channels_failed")，中止当前流程并向上层传播

    def breaker_states(self) -> dict[str, str]: # 调用 breaker_states：执行对应业务步骤
        return {name: cb.state for name, cb in self._breakers.items()}  # 返回数据条目、名称，作为本步骤输出

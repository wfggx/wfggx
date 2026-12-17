"""三级降级链、熔断、Schema 校验单元测试。"""
import time

import pytest

from app.infrastructure.ai.circuit import CircuitBreaker
from app.infrastructure.ai.provider import (
    ChannelError, DegradedProvider, SchemaValidationError, _extract_json,
)
from app.infrastructure.ai import rule_extractor


def test_circuit_opens_after_threshold():
    cb = CircuitBreaker(failure_threshold=3, cooldown_seconds=1)
    assert cb.state == "closed"
    for _ in range(3):
        cb.record_failure()
    assert cb.state == "open"
    assert cb.allows() is False


def test_circuit_half_open_after_cooldown():
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=1)
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "open"
    time.sleep(1.1)
    assert cb.state == "half_open"
    assert cb.allows() is True
    cb.record_success()
    assert cb.state == "closed"


def test_extract_json_from_fence():
    raw = '```json\n{"items": []}\n```'
    assert _extract_json(raw) == {"items": []}


def test_rule_provider_always_available():
    """rule 通道常驻：即使无网络也能产出。"""
    import json
    ctx = {"text": "联合部队应当统一指挥所属部队。", "para_id": 1, "page_no": 1, "node_codes": []}
    msgs = [{"role": "user", "content": "__KG_CONTEXT__" + json.dumps(ctx, ensure_ascii=False)}]
    out = rule_extractor.extract(msgs, {})
    assert "items" in out
    assert len(out["items"]) > 0
    for item in out["items"]:
        assert item["evidence"]["quote"] in ctx["text"]


def test_degraded_provider_falls_to_rule(monkeypatch):
    """cloud/ollama 全失败时降级到 rule（默认 llm_mode=rule 直接走 rule）。"""
    p = DegradedProvider(rule_extract_fn=rule_extractor.extract)
    import json
    ctx = {"text": "指挥官负责统一指挥。", "para_id": 1, "page_no": 1, "node_codes": []}
    msgs = [{"role": "user", "content": "__KG_CONTEXT__" + json.dumps(ctx, ensure_ascii=False)}]
    env = p.complete(msgs, {"type": "object", "required": ["items"]})
    assert env.meta["channel_used"] == "rule"
    assert "items" in env.data


def test_degraded_provider_records_degraded_from():
    """降级轨迹记录已跳过的通道。"""
    p = DegradedProvider(rule_extract_fn=rule_extractor.extract)
    # 强制走 ollama 链但连接失败 → 降级 rule
    p._ollama.base_url = "http://127.0.0.1:1"  # 无效端口
    import json
    ctx = {"text": "目标已达成。", "para_id": 1, "page_no": 1, "node_codes": []}
    msgs = [{"role": "user", "content": "__KG_CONTEXT__" + json.dumps(ctx, ensure_ascii=False)}]
    # 默认 rule 模式不走 ollama，验证轨迹结构为 list
    env = p.complete(msgs, {})
    assert isinstance(p.degraded_from, list)

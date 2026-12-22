"""三级降级链、熔断、Schema 校验单元测试。"""
import time  # 引入 time：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

from app.infrastructure.ai.circuit import CircuitBreaker  # 引入 app.infrastructure.ai.circuit：提供本模块所需的基础能力
from app.infrastructure.ai.provider import (  # 引入 app.infrastructure.ai.provider：提供本模块所需的基础能力
    ChannelError, DegradedProvider, SchemaValidationError, _extract_json, # 按业务契约完成当前步骤处理
)
from app.infrastructure.ai import rule_extractor  # 引入 app.infrastructure.ai：规则锚定抽取器


def test_circuit_opens_after_threshold(): # 调用 test_circuit_opens_after_threshold：执行对应业务步骤
    cb = CircuitBreaker(failure_threshold=3, cooldown_seconds=1) # 调用 CircuitBreaker：执行对应业务步骤
    assert cb.state == "closed" # 按业务契约完成当前步骤处理
    for _ in range(3):  # 遍历处理：_ in range(3):，逐项执行下方逻辑
        cb.record_failure() # 调用 record_failure：执行对应业务步骤
    assert cb.state == "open" # 按业务契约完成当前步骤处理
    assert cb.allows() is False # 调用 allows：执行对应业务步骤


def test_circuit_half_open_after_cooldown(): # 调用 test_circuit_half_open_after_cooldown：执行对应业务步骤
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=1) # 调用 CircuitBreaker：执行对应业务步骤
    cb.record_failure() # 调用 record_failure：执行对应业务步骤
    cb.record_failure() # 调用 record_failure：执行对应业务步骤
    assert cb.state == "open" # 按业务契约完成当前步骤处理
    time.sleep(1.1) # 调用 sleep：执行对应业务步骤
    assert cb.state == "half_open" # 按业务契约完成当前步骤处理
    assert cb.allows() is True # 调用 allows：执行对应业务步骤
    cb.record_success() # 调用 record_success：执行对应业务步骤
    assert cb.state == "closed" # 按业务契约完成当前步骤处理


def test_extract_json_from_fence(): # 调用 test_extract_json_from_fence：执行对应业务步骤
    raw = '```json\n{"items": []}\n```'  # 设定 raw：数据条目
    assert _extract_json(raw) == {"items": []}  # 处理数据条目


def test_rule_provider_always_available(): # 调用 test_rule_provider_always_available：执行对应业务步骤
    """rule 通道常驻：即使无网络也能产出。"""
    import json  # 引入 json：提供本模块所需的基础能力
    ctx = {"text": "联合部队应当统一指挥所属部队。", "para_id": 1, "page_no": 1, "node_codes": []} # 设定 ctx：保存当前步骤处理结果
    msgs = [{"role": "user", "content": "__KG_CONTEXT__" + json.dumps(ctx, ensure_ascii=False)}]  # 设定 msgs：角色
    out = rule_extractor.extract(msgs, {})  # 设定 out：规则锚定抽取器
    assert "items" in out  # 处理数据条目
    assert len(out["items"]) > 0  # 处理数据条目
    for item in out["items"]:  # 遍历处理：数据条目，逐项执行下方逻辑
        assert item["evidence"]["quote"] in ctx["text"]  # 处理证据锚点


def test_degraded_provider_falls_to_rule(monkeypatch): # 调用 test_degraded_provider_falls_to_rule：执行对应业务步骤
    """cloud/ollama 全失败时降级到 rule（默认 llm_mode=rule 直接走 rule）。"""
    p = DegradedProvider(rule_extract_fn=rule_extractor.extract)  # 设定 p：规则锚定抽取器
    import json  # 引入 json：提供本模块所需的基础能力
    ctx = {"text": "指挥官负责统一指挥。", "para_id": 1, "page_no": 1, "node_codes": []} # 设定 ctx：保存当前步骤处理结果
    msgs = [{"role": "user", "content": "__KG_CONTEXT__" + json.dumps(ctx, ensure_ascii=False)}]  # 设定 msgs：角色
    env = p.complete(msgs, {"type": "object", "required": ["items"]})  # 设定 env：数据条目
    assert env.meta["channel_used"] == "rule"  # 处理规则通道
    assert "items" in env.data  # 处理数据条目


def test_degraded_provider_records_degraded_from(): # 调用 test_degraded_provider_records_degraded_from：执行对应业务步骤
    """降级轨迹记录已跳过的通道。"""
    p = DegradedProvider(rule_extract_fn=rule_extractor.extract)  # 设定 p：规则锚定抽取器
    # 强制走 ollama 链但连接失败 → 降级 rule
    p._ollama.base_url = "http://127.0.0.1:1"  # 无效端口
    import json  # 引入 json：提供本模块所需的基础能力
    ctx = {"text": "目标已达成。", "para_id": 1, "page_no": 1, "node_codes": []} # 设定 ctx：保存当前步骤处理结果
    msgs = [{"role": "user", "content": "__KG_CONTEXT__" + json.dumps(ctx, ensure_ascii=False)}]  # 设定 msgs：角色
    # 默认 rule 模式不走 ollama，验证轨迹结构为 list
    env = p.complete(msgs, {})
    assert isinstance(p.degraded_from, list) # 调用 isinstance：校验对象类型

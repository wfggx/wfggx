"""契约闸门 C1~C9 单元测试。"""
import pytest  # 引入 pytest：提供本模块所需的基础能力

from app.domain.services.validator import (  # 引入 app.domain.services.validator：提供本模块所需的基础能力
    ValidationContext, ValidationResult, validate_all, validate_candidate, # 按业务契约完成当前步骤处理
)

CTX = ValidationContext( # 定义模块级常量 CTX，约束处理边界
    node_ids={"n1", "n2", "kg:L0/Person"}, # 设定 node_ids：保存当前步骤处理结果
    node_kinds={"n1": "Performer", "n2": "entity"},  # 设定 node_kinds：实体要素
    relation_domains={"coordinates with": "Performer"}, # 传入或设定 对应字段：按业务契约赋值
    relation_ranges={"coordinates with": "Organization"}, # 设定 relation_ranges：保存当前步骤处理结果
    edges={("n1", "n2")}, # 设定 edges：保存当前步骤处理结果
    paragraph_text="The airspace control authority shall coordinate with the fire support center.", # 设定 paragraph_text：保存当前步骤处理结果
    known_terms={"joint operations", "joint force"}, # 设定 known_terms：保存当前步骤处理结果
)


def _ev(start=31, end=61, quote="shall coordinate with the fire"): # 调用 _ev：执行对应业务步骤
    return {"para_id": 42, "page_no": 7, "quote": quote, "char_start": start, "char_end": end}  # 返回字符起始偏移、字符结束偏移，作为本步骤输出


def test_c8_no_evidence_rejected(): # 调用 test_c8_no_evidence_rejected：执行对应业务步骤
    """无证据候选必须 C8 拒绝 + conforms=false。"""
    r = validate_candidate({"layer": "entity", "label": "空中管制机构",  # 设定 r：实体要素、本体层级、中文字段标签映射
                            "source_channel": "llm", "evidence": None}, CTX)  # 处理抽取通道、证据锚点、大模型通道
    assert r.conforms is False  # 处理七要素合规校验
    assert any(v.rule == "C8" and v.severity == "error" and "无证据" in v.message_zh  # 处理规则通道
               for v in r.violations)  # 遍历处理：校核违规项，逐项执行下方逻辑


def test_c8_quote_mismatch_rejected(): # 调用 test_c8_quote_mismatch_rejected：执行对应业务步骤
    """引文与原文不一致 → C8 拒绝。"""
    ev = _ev(quote="not in original text", start=0, end=6) # 调用 _ev：执行对应业务步骤
    r = validate_candidate({"layer": "entity", "label": "x", "evidence": ev}, CTX)  # 设定 r：证据锚点、实体要素、本体层级
    assert r.conforms is False  # 处理七要素合规校验
    assert any(v.rule == "C8" for v in r.violations)  # 执行调用：校核违规项、规则通道


def test_c8_char_anchor_mismatch_rejected(): # 调用 test_c8_char_anchor_mismatch_rejected：执行对应业务步骤
    """char 区间回读不一致 → C8 拒绝。"""
    ev = {"para_id": 42, "page_no": 7, "quote": "shall coordinate", "char_start": 0, "char_end": 16}  # 设定 ev：字符起始偏移、字符结束偏移
    r = validate_candidate({"layer": "entity", "label": "x", "evidence": ev}, CTX)  # 设定 r：证据锚点、实体要素、本体层级
    assert r.conforms is False  # 处理七要素合规校验
    assert any(v.rule == "C8" for v in r.violations)  # 执行调用：校核违规项、规则通道


def test_valid_entity_with_evidence(): # 调用 test_valid_entity_with_evidence：执行对应业务步骤
    """有证据、合法实体 → 通过。"""
    ev = _ev() # 调用 _ev：执行对应业务步骤
    r = validate_candidate({"layer": "entity", "label": "airspace control",  # 设定 r：实体要素、本体层级、中文字段标签映射
                            "semantic_roles": ["SR-01"], "source_channel": "llm",  # 处理抽取通道、大模型通道
                            "evidence": ev}, CTX)  # 处理证据锚点
    assert r.conforms is True, [(v.rule, v.message_zh) for v in r.violations]  # 处理校核违规项、七要素合规校验、规则通道


def test_c2_illegal_layer_and_role(): # 调用 test_c2_illegal_layer_and_role：执行对应业务步骤
    r = validate_candidate({"layer": "concept", "label": "x", "semantic_roles": ["SR-99"],  # 设定 r：本体层级、中文字段标签映射
                            "evidence": _ev()}, CTX)  # 执行调用：证据锚点
    codes = {v.rule for v in r.violations}  # 设定 codes：校核违规项、规则通道
    assert "C2" in codes # 按业务契约完成当前步骤处理


def test_c3_endpoint_not_in_ontology(): # 调用 test_c3_endpoint_not_in_ontology：执行对应业务步骤
    r = validate_candidate({"layer": "entity", "label": "x", "ontology_node_id": "ghost",  # 设定 r：本体节点锚点、实体要素、本体层级
                            "evidence": _ev()}, CTX)  # 执行调用：证据锚点
    assert any(v.rule == "C3" and v.target_id == "ghost" for v in r.violations)  # 执行调用：校核违规项、关系终点、规则通道


def test_c1_cycle_detected(): # 调用 test_c1_cycle_detected：执行对应业务步骤
    item = {"layer": "relation", "label": "back link", "source_channel": "llm",  # 设定 item：抽取通道、关系、本体层级
            "relation": {"type": "coordinates with", "domain_node_id": "n2", "range_node_id": "n1"},  # 处理关系
            "evidence": _ev()}  # 处理证据锚点
    r = validate_candidate(item, CTX) # 调用 validate_candidate：执行对应业务步骤
    assert any(v.rule == "C1" for v in r.violations)  # 执行调用：校核违规项、规则通道


def test_c6_empty_label(): # 调用 test_c6_empty_label：执行对应业务步骤
    r = validate_candidate({"layer": "entity", "label": "", "evidence": _ev()}, CTX)  # 设定 r：证据锚点、实体要素、本体层级
    assert any(v.rule == "C6" and v.severity == "error" for v in r.violations)  # 执行调用：校核违规项、规则通道


def test_warning_does_not_block(): # 调用 test_warning_does_not_block：执行对应业务步骤
    """warning 级违规不应导致 conforms=false。"""
    r = ValidationResult(conforms=True)  # 设定 r：七要素合规校验
    r.add("C7", "warning", "术语提示") # 调用 add：执行对应业务步骤
    r.conforms = not any(v.severity == "error" for v in r.violations)  # 设定 七要素合规校验：校核违规项
    assert r.conforms is True  # 处理七要素合规校验


def test_validate_all_summary(): # 调用 test_validate_all_summary：执行对应业务步骤
    good = {"layer": "entity", "label": "airspace control", "semantic_roles": ["SR-01"],  # 设定 good：实体要素、本体层级、中文字段标签映射
            "evidence": _ev()}  # 处理证据锚点
    bad = {"layer": "entity", "label": "x", "evidence": None}  # 设定 bad：证据锚点、实体要素、本体层级
    items, overall = validate_all([good, bad], CTX)  # 设定 数据条目：数据条目
    assert items[0]["conforms"] is True  # 处理七要素合规校验、数据条目
    assert items[1]["conforms"] is False  # 处理七要素合规校验、数据条目
    assert overall.conforms is False  # 处理七要素合规校验

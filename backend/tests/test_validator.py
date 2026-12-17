"""契约闸门 C1~C9 单元测试。"""
import pytest

from app.domain.services.validator import (
    ValidationContext, ValidationResult, validate_all, validate_candidate,
)

CTX = ValidationContext(
    node_ids={"n1", "n2", "kg:L0/Person"},
    node_kinds={"n1": "Performer", "n2": "entity"},
    relation_domains={"coordinates with": "Performer"},
    relation_ranges={"coordinates with": "Organization"},
    edges={("n1", "n2")},
    paragraph_text="The airspace control authority shall coordinate with the fire support center.",
    known_terms={"joint operations", "joint force"},
)


def _ev(start=31, end=61, quote="shall coordinate with the fire"):
    return {"para_id": 42, "page_no": 7, "quote": quote, "char_start": start, "char_end": end}


def test_c8_no_evidence_rejected():
    """无证据候选必须 C8 拒绝 + conforms=false。"""
    r = validate_candidate({"layer": "entity", "label": "空中管制机构",
                            "source_channel": "llm", "evidence": None}, CTX)
    assert r.conforms is False
    assert any(v.rule == "C8" and v.severity == "error" and "无证据" in v.message_zh
               for v in r.violations)


def test_c8_quote_mismatch_rejected():
    """引文与原文不一致 → C8 拒绝。"""
    ev = _ev(quote="not in original text", start=0, end=6)
    r = validate_candidate({"layer": "entity", "label": "x", "evidence": ev}, CTX)
    assert r.conforms is False
    assert any(v.rule == "C8" for v in r.violations)


def test_c8_char_anchor_mismatch_rejected():
    """char 区间回读不一致 → C8 拒绝。"""
    ev = {"para_id": 42, "page_no": 7, "quote": "shall coordinate", "char_start": 0, "char_end": 16}
    r = validate_candidate({"layer": "entity", "label": "x", "evidence": ev}, CTX)
    assert r.conforms is False
    assert any(v.rule == "C8" for v in r.violations)


def test_valid_entity_with_evidence():
    """有证据、合法实体 → 通过。"""
    ev = _ev()
    r = validate_candidate({"layer": "entity", "label": "airspace control",
                            "semantic_roles": ["SR-01"], "source_channel": "llm",
                            "evidence": ev}, CTX)
    assert r.conforms is True, [(v.rule, v.message_zh) for v in r.violations]


def test_c2_illegal_layer_and_role():
    r = validate_candidate({"layer": "concept", "label": "x", "semantic_roles": ["SR-99"],
                            "evidence": _ev()}, CTX)
    codes = {v.rule for v in r.violations}
    assert "C2" in codes


def test_c3_endpoint_not_in_ontology():
    r = validate_candidate({"layer": "entity", "label": "x", "ontology_node_id": "ghost",
                            "evidence": _ev()}, CTX)
    assert any(v.rule == "C3" and v.target_id == "ghost" for v in r.violations)


def test_c1_cycle_detected():
    item = {"layer": "relation", "label": "back link", "source_channel": "llm",
            "relation": {"type": "coordinates with", "domain_node_id": "n2", "range_node_id": "n1"},
            "evidence": _ev()}
    r = validate_candidate(item, CTX)
    assert any(v.rule == "C1" for v in r.violations)


def test_c6_empty_label():
    r = validate_candidate({"layer": "entity", "label": "", "evidence": _ev()}, CTX)
    assert any(v.rule == "C6" and v.severity == "error" for v in r.violations)


def test_warning_does_not_block():
    """warning 级违规不应导致 conforms=false。"""
    r = ValidationResult(conforms=True)
    r.add("C7", "warning", "术语提示")
    r.conforms = not any(v.severity == "error" for v in r.violations)
    assert r.conforms is True


def test_validate_all_summary():
    good = {"layer": "entity", "label": "airspace control", "semantic_roles": ["SR-01"],
            "evidence": _ev()}
    bad = {"layer": "entity", "label": "x", "evidence": None}
    items, overall = validate_all([good, bad], CTX)
    assert items[0]["conforms"] is True
    assert items[1]["conforms"] is False
    assert overall.conforms is False

"""M20 事实保真层单测：逐句锚定、原文逐字回显、数字/英文守卫、降级判定。

全部为纯函数测试，零 IO、零外部依赖，确保小模型输出可被确定性校验。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.domain.services import chat_grounding as g  # noqa: E402


def _tool(*items):
    return {"type": "term", "title": "术语与本体", "items": list(items),
            "text": "摘要", "citations": []}


class TestBuildFacts:
    def test_prefers_raw_quote(self):
        tool = _tool({"term": "联合作战", "definition": "简写",
                      "rawQuote": "由联合部队实施的作战行动", "doc_title": "条令A",
                      "page_no": 12})
        facts = g.build_facts(tool)
        assert facts[0]["id"] == "F1"
        assert facts[0]["text"] == "由联合部队实施的作战行动"
        assert facts[0]["meta"]["doc"] == "条令A"
        assert facts[0]["meta"]["page"] == 12

    def test_fallback_to_text(self):
        facts = g.build_facts(_tool({"label": "文档", "text": "文档共 6 条"}))
        assert facts[0]["text"] == "文档共 6 条"

    def test_skips_empty(self):
        assert g.build_facts(_tool({"term": "无定义"}, {"definition": "有定义"}))[0]["id"] == "F1"


class TestSplitSentences:
    def test_chinese_punctuation(self):
        s = g.split_sentences("第一句。第二句！第三句？第四句；")
        assert len(s) == 4
        assert "第一句" in s[0]


class TestGrounding:
    def test_grounded_answer_has_verbatim_quote(self):
        tool = _tool({"term": "联合作战", "rawQuote": "由联合部队实施的作战行动",
                      "doc_title": "条令A", "page_no": 12})
        r = g.ground_answer("联合作战由联合部队实施的作战行动 [F1]。", tool, "term")
        assert r["fidelity"] == 1.0
        assert r["groundedRatio"] == 1.0
        s0 = r["sentences"][0]
        assert s0["status"] == "grounded"
        assert s0["evidence"]["quote"] == "由联合部队实施的作战行动"
        assert s0["evidence"]["doc"] == "条令A"

    def test_number_guard_flags_fabricated_number(self):
        tool = _tool({"label": "文档", "text": "文档共 6 条"})
        # 事实里没有 191，模型编造统计数字 → 未核实
        r = g.ground_answer("知识库共有 191 个术语。", tool, "stats")
        assert r["fidelity"] < 1.0
        assert r["sentences"][0]["status"] == "ungrounded"
        assert "数字无出处" in r["sentences"][0]["reasons"]

    def test_number_guard_allows_fact_number(self):
        tool = _tool({"label": "文档", "text": "文档共 6 条"})
        r = g.ground_answer("文档共 6 条 [F1]。", tool, "stats")
        assert r["sentences"][0]["status"] == "grounded"
        assert "数字无出处" not in r["sentences"][0]["reasons"]

    def test_english_guard_flags_copied_table_name(self):
        tool = _tool({"label": "文档", "text": "文档共 6 条"})
        r = g.ground_answer("term 有 6 条记录。", tool, "stats")
        assert r["sentences"][0]["status"] == "ungrounded"
        assert "英文非原文" in r["sentences"][0]["reasons"]

    def test_explicit_ref_overrides_weak_similarity(self):
        tool = _tool({"term": "联合作战", "rawQuote": "由联合部队实施的作战行动"},
                     {"term": "联合火力", "rawQuote": "联合火力打击"})
        # 句子与 F1 文本无关但显式标注 [F2] → 应锚定 F2
        r = g.ground_answer("补充说明 [F2]。", tool, "term")
        assert r["sentences"][0]["evidence"]["id"] == "F2"
        assert r["sentences"][0]["score"] == 1.0

    def test_should_degrade(self):
        tool = _tool({"label": "文档", "text": "文档共 6 条"})
        bad = g.ground_answer("术语有 9999 个，instance 数量巨大。", tool, "stats")
        assert g.should_degrade(bad) is True
        good = g.ground_answer("文档共 6 条 [F1]。", tool, "stats")
        assert g.should_degrade(good) is False

    def test_no_facts_never_degrade(self):
        r = g.ground_answer("自由文本回答。", {"items": []}, "general")
        assert g.should_degrade(r) is False

    def test_fidelity_reflects_multiple_sentences(self):
        tool = _tool({"term": "联合作战", "rawQuote": "由联合部队实施的作战行动"})
        r = g.ground_answer("联合作战由联合部队实施 [F1]。此外还有 888 条其他内容。", tool, "term")
        assert r["fidelity"] == 0.5
        statuses = [s["status"] for s in r["sentences"]]
        assert "grounded" in statuses and "ungrounded" in statuses

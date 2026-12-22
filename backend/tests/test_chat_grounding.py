"""M20 事实保真层单测：逐句锚定、原文逐字回显、数字/英文守卫、降级判定。

全部为纯函数测试，零 IO、零外部依赖，确保小模型输出可被确定性校验。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.domain.services import chat_grounding as g  # noqa: E402


def _tool(*items):  # 定义 _tool：数据条目
    return {"type": "term", "title": "术语与本体", "items": list(items),  # 返回标题、数据条目、运行术语库，作为本步骤输出
            "text": "摘要", "citations": []} # 映射 text → 摘要", "citations": []，用于筛选与中文展示


class TestBuildFacts:  # 定义类 TestBuildFacts：承载领域数据结构与行为
    def test_prefers_raw_quote(self): # 调用 test_prefers_raw_quote：执行对应业务步骤
        tool = _tool({"term": "联合作战", "definition": "简写",  # 设定 tool：权威定义、运行术语库
                      "rawQuote": "由联合部队实施的作战行动", "doc_title": "条令A", # 映射 rawQuote → 由联合部队实施的作战行动", "doc_title": "条令A，用于筛选与中文展示
                      "page_no": 12}) # 映射 page_no → 12})，用于筛选与中文展示
        facts = g.build_facts(tool) # 调用 build_facts：执行对应业务步骤
        assert facts[0]["id"] == "F1" # 按业务契约完成当前步骤处理
        assert facts[0]["text"] == "由联合部队实施的作战行动" # 按业务契约完成当前步骤处理
        assert facts[0]["meta"]["doc"] == "条令A" # 按业务契约完成当前步骤处理
        assert facts[0]["meta"]["page"] == 12  # 处理页码

    def test_fallback_to_text(self): # 调用 test_fallback_to_text：执行对应业务步骤
        facts = g.build_facts(_tool({"label": "文档", "text": "文档共 6 条"}))  # 设定 facts：中文字段标签映射
        assert facts[0]["text"] == "文档共 6 条" # 按业务契约完成当前步骤处理

    def test_skips_empty(self): # 调用 test_skips_empty：执行对应业务步骤
        assert g.build_facts(_tool({"term": "无定义"}, {"definition": "有定义"}))[0]["id"] == "F1"  # 处理权威定义、运行术语库


class TestSplitSentences:  # 定义类 TestSplitSentences：承载领域数据结构与行为
    def test_chinese_punctuation(self): # 调用 test_chinese_punctuation：执行对应业务步骤
        s = g.split_sentences("第一句。第二句！第三句？第四句；") # 调用 split_sentences：执行对应业务步骤
        assert len(s) == 4 # 调用 len：获取集合长度
        assert "第一句" in s[0] # 按业务契约完成当前步骤处理


class TestGrounding:  # 定义类 TestGrounding：承载领域数据结构与行为
    def test_grounded_answer_has_verbatim_quote(self): # 调用 test_grounded_answer_has_verbatim_quote：执行对应业务步骤
        tool = _tool({"term": "联合作战", "rawQuote": "由联合部队实施的作战行动",  # 设定 tool：运行术语库
                      "doc_title": "条令A", "page_no": 12}) # 映射 doc_title → 条令A", "page_no": 12})，用于筛选与中文展示
        r = g.ground_answer("联合作战由联合部队实施的作战行动 [F1]。", tool, "term")  # 设定 r：运行术语库
        assert r["fidelity"] == 1.0 # 按业务契约完成当前步骤处理
        assert r["groundedRatio"] == 1.0 # 按业务契约完成当前步骤处理
        s0 = r["sentences"][0] # 设定 s0：保存当前步骤处理结果
        assert s0["status"] == "grounded"  # 处理状态
        assert s0["evidence"]["quote"] == "由联合部队实施的作战行动"  # 处理证据锚点
        assert s0["evidence"]["doc"] == "条令A"  # 处理证据锚点

    def test_number_guard_flags_fabricated_number(self): # 调用 test_number_guard_flags_fabricated_number：执行对应业务步骤
        tool = _tool({"label": "文档", "text": "文档共 6 条"})  # 设定 tool：中文字段标签映射
        # 事实里没有 191，模型编造统计数字 → 未核实
        r = g.ground_answer("知识库共有 191 个术语。", tool, "stats")
        assert r["fidelity"] < 1.0 # 按业务契约完成当前步骤处理
        assert r["sentences"][0]["status"] == "ungrounded"  # 处理状态
        assert "数字无出处" in r["sentences"][0]["reasons"] # 按业务契约完成当前步骤处理

    def test_number_guard_allows_fact_number(self): # 调用 test_number_guard_allows_fact_number：执行对应业务步骤
        tool = _tool({"label": "文档", "text": "文档共 6 条"})  # 设定 tool：中文字段标签映射
        r = g.ground_answer("文档共 6 条 [F1]。", tool, "stats") # 调用 ground_answer：执行对应业务步骤
        assert r["sentences"][0]["status"] == "grounded"  # 处理状态
        assert "数字无出处" not in r["sentences"][0]["reasons"] # 按业务契约完成当前步骤处理

    def test_english_guard_flags_copied_table_name(self): # 调用 test_english_guard_flags_copied_table_name：执行对应业务步骤
        tool = _tool({"label": "文档", "text": "文档共 6 条"})  # 设定 tool：中文字段标签映射
        r = g.ground_answer("term 有 6 条记录。", tool, "stats")  # 设定 r：运行术语库
        assert r["sentences"][0]["status"] == "ungrounded"  # 处理状态
        assert "英文非原文" in r["sentences"][0]["reasons"] # 按业务契约完成当前步骤处理

    def test_explicit_ref_overrides_weak_similarity(self): # 调用 test_explicit_ref_overrides_weak_similarity：执行对应业务步骤
        tool = _tool({"term": "联合作战", "rawQuote": "由联合部队实施的作战行动"},  # 设定 tool：运行术语库
                     {"term": "联合火力", "rawQuote": "联合火力打击"})  # 处理运行术语库
        # 句子与 F1 文本无关但显式标注 [F2] → 应锚定 F2
        r = g.ground_answer("补充说明 [F2]。", tool, "term")
        assert r["sentences"][0]["evidence"]["id"] == "F2"  # 处理证据锚点
        assert r["sentences"][0]["score"] == 1.0 # 按业务契约完成当前步骤处理

    def test_should_degrade(self): # 调用 test_should_degrade：执行对应业务步骤
        tool = _tool({"label": "文档", "text": "文档共 6 条"})  # 设定 tool：中文字段标签映射
        bad = g.ground_answer("术语有 9999 个，instance 数量巨大。", tool, "stats")  # 设定 bad：知识实例
        assert g.should_degrade(bad) is True # 调用 should_degrade：执行对应业务步骤
        good = g.ground_answer("文档共 6 条 [F1]。", tool, "stats") # 调用 ground_answer：执行对应业务步骤
        assert g.should_degrade(good) is False # 调用 should_degrade：执行对应业务步骤

    def test_no_facts_never_degrade(self): # 调用 test_no_facts_never_degrade：执行对应业务步骤
        r = g.ground_answer("自由文本回答。", {"items": []}, "general")  # 设定 r：数据条目
        assert g.should_degrade(r) is False # 调用 should_degrade：执行对应业务步骤

    def test_fidelity_reflects_multiple_sentences(self): # 调用 test_fidelity_reflects_multiple_sentences：执行对应业务步骤
        tool = _tool({"term": "联合作战", "rawQuote": "由联合部队实施的作战行动"})  # 设定 tool：运行术语库
        r = g.ground_answer("联合作战由联合部队实施 [F1]。此外还有 888 条其他内容。", tool, "term")  # 设定 r：运行术语库
        assert r["fidelity"] == 0.5 # 按业务契约完成当前步骤处理
        statuses = [s["status"] for s in r["sentences"]]  # 设定 statuses：状态
        assert "grounded" in statuses and "ungrounded" in statuses # 按业务契约完成当前步骤处理

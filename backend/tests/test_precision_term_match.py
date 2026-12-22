"""精准度底座单测：词形归一、别名入典、停用词过滤。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.domain.services.term_match import (  # 引入 app.domain.services.term_match：提供本模块所需的基础能力
    build_pattern, is_stopword_surface, match_spans, normalize_key, # 按业务契约完成当前步骤处理
)


class TestNormalizeKey:  # 定义类 TestNormalizeKey：承载领域数据结构与行为
    def test_cjk_folds_spaces(self): # 调用 test_cjk_folds_spaces：执行对应业务步骤
        assert normalize_key("联合作战") == "联合作战" # 调用 normalize_key：执行对应业务步骤
        assert normalize_key("联合 作战") == "联合作战" # 调用 normalize_key：执行对应业务步骤

    def test_en_plural_and_hyphen(self): # 调用 test_en_plural_and_hyphen：执行对应业务步骤
        assert normalize_key("Joint Forces") == "joint force" # 调用 normalize_key：执行对应业务步骤
        assert normalize_key("fire-team") == "fire team" # 调用 normalize_key：执行对应业务步骤
        assert normalize_key("The Objective") == "objective" # 调用 normalize_key：执行对应业务步骤
        assert normalize_key("Nonlethal Direct Fire Attacks") == "nonlethal direct fire attack" # 调用 normalize_key：执行对应业务步骤

    def test_asymmetric_plural_preserved(self): # 调用 test_asymmetric_plural_preserved：执行对应业务步骤
        # ss/us/is 结尾不应被误删
        assert normalize_key("analysis") == "analysis"
        assert normalize_key("task force") == "task force"  # 处理任务要素


class TestBuildPattern:  # 定义类 TestBuildPattern：承载领域数据结构与行为
    def test_en_plural_matches_singular_surface(self): # 调用 test_en_plural_matches_singular_surface：执行对应业务步骤
        pat = build_pattern("joint force commander") # 调用 build_pattern：执行对应业务步骤
        assert pat.search("The joint force commanders directed") # 调用 search：执行对应业务步骤
        assert pat.search("JOINT FORCE COMMANDER") # 调用 search：执行对应业务步骤
        assert pat.search("joint-force commander") # 调用 search：执行对应业务步骤

    def test_word_boundary_avoids_substring_fp(self): # 调用 test_word_boundary_avoids_substring_fp：执行对应业务步骤
        pat = build_pattern("team") # 调用 build_pattern：执行对应业务步骤
        assert not pat.search("teamwork") # 调用 search：执行对应业务步骤
        assert not pat.search("steaming") # 调用 search：执行对应业务步骤
        assert pat.search("the team advanced") # 调用 search：执行对应业务步骤

    def test_cjk_literal(self): # 调用 test_cjk_literal：执行对应业务步骤
        spans = match_spans("实施联合火力打击行动", "联合火力") # 调用 match_spans：执行对应业务步骤
        assert spans == [(2, 6)] # 按业务契约完成当前步骤处理

    def test_irregular_plural(self): # 调用 test_irregular_plural：执行对应业务步骤
        pat = build_pattern("capability")  # 设定 pat：能力
        assert pat.search("joint capabilities") # 调用 search：执行对应业务步骤
        pat2 = build_pattern("objective") # 调用 build_pattern：执行对应业务步骤
        assert pat2.search("strategic objectives") # 调用 search：执行对应业务步骤


class TestStopword:  # 定义类 TestStopword：承载领域数据结构与行为
    @pytest.mark.parametrize("s", ["The Movement", "Time To", "No Unit", "a", "to"]) # 调用 parametrize：执行对应业务步骤
    def test_stopwords_rejected(self, s): # 调用 test_stopwords_rejected：执行对应业务步骤
        assert is_stopword_surface(s) # 调用 is_stopword_surface：执行对应业务步骤

    @pytest.mark.parametrize("s", ["联合火力", "joint force", "rules of engagement"]) # 调用 parametrize：执行对应业务步骤
    def test_domain_terms_kept(self, s): # 调用 test_domain_terms_kept：执行对应业务步骤
        assert not is_stopword_surface(s) # 调用 is_stopword_surface：执行对应业务步骤

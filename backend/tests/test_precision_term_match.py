"""精准度底座单测：词形归一、别名入典、停用词过滤。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.domain.services.term_match import (
    build_pattern, is_stopword_surface, match_spans, normalize_key,
)


class TestNormalizeKey:
    def test_cjk_folds_spaces(self):
        assert normalize_key("联合作战") == "联合作战"
        assert normalize_key("联合 作战") == "联合作战"

    def test_en_plural_and_hyphen(self):
        assert normalize_key("Joint Forces") == "joint force"
        assert normalize_key("fire-team") == "fire team"
        assert normalize_key("The Objective") == "objective"
        assert normalize_key("Nonlethal Direct Fire Attacks") == "nonlethal direct fire attack"

    def test_asymmetric_plural_preserved(self):
        # ss/us/is 结尾不应被误删
        assert normalize_key("analysis") == "analysis"
        assert normalize_key("task force") == "task force"


class TestBuildPattern:
    def test_en_plural_matches_singular_surface(self):
        pat = build_pattern("joint force commander")
        assert pat.search("The joint force commanders directed")
        assert pat.search("JOINT FORCE COMMANDER")
        assert pat.search("joint-force commander")

    def test_word_boundary_avoids_substring_fp(self):
        pat = build_pattern("team")
        assert not pat.search("teamwork")
        assert not pat.search("steaming")
        assert pat.search("the team advanced")

    def test_cjk_literal(self):
        spans = match_spans("实施联合火力打击行动", "联合火力")
        assert spans == [(2, 6)]

    def test_irregular_plural(self):
        pat = build_pattern("capability")
        assert pat.search("joint capabilities")
        pat2 = build_pattern("objective")
        assert pat2.search("strategic objectives")


class TestStopword:
    @pytest.mark.parametrize("s", ["The Movement", "Time To", "No Unit", "a", "to"])
    def test_stopwords_rejected(self, s):
        assert is_stopword_surface(s)

    @pytest.mark.parametrize("s", ["联合火力", "joint force", "rules of engagement"])
    def test_domain_terms_kept(self, s):
        assert not is_stopword_surface(s)

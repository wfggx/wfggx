"""本体治理单测：重复主名合并、领域推断、幂等性。"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.migrate import migrate
from app.db.seed import seed_all
from app.domain.services import ontology_governance_service as gov


@pytest.fixture()
def db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    migrate(engine)
    seed_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()
    engine.dispose()
    try:
        os.unlink(path)
    except OSError:
        pass  # Windows 文件锁，临时文件无害


class TestInferDomain:
    @pytest.mark.parametrize("label,expected", [
        ("交战规则", "Rule"),
        ("联合火力打击", "ResourceFlow"),
        ("联合部队指挥官", "Performer"),
        ("联合作战区域", "Location"),
        ("效果度量", "Goals"),
    ])
    def test_signal_words(self, label, expected):
        assert gov.infer_domain(label) == expected

    def test_no_signal_returns_none(self):
        assert gov.infer_domain("某某") is None


class TestMergeDuplicates:
    def test_merges_and_is_idempotent(self, db):
        # 造两条重复主名
        db.execute(text("INSERT INTO term(canonical,language,source,workflow_status,created_at,updated_at) "
                        "VALUES('测试重复术语','zh','extracted','confirmed',datetime('now'),datetime('now'))"))
        db.execute(text("INSERT INTO term(canonical,language,source,workflow_status,created_at,updated_at) "
                        "VALUES('测试重复术语','zh','extracted','confirmed',datetime('now'),datetime('now'))"))
        db.commit()
        r1 = gov.merge_duplicate_terms(db, user_id=1, user_name="t")
        assert r1["terms_merged"] >= 1
        r2 = gov.merge_duplicate_terms(db, user_id=1, user_name="t")
        # 第二次不应再合并重复的"测试重复术语"（已软删）
        assert r2["terms_merged"] == 0


class TestGovernFull:
    def test_govern_is_idempotent(self, db):
        r1 = gov.govern(db, user_id=1, user_name="t")
        # 再跑一次：不应新增链接/边/合并
        edges_before = db.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()
        links_before = db.execute(text("SELECT COUNT(*) FROM term_ontology_link")).scalar_one()
        r2 = gov.govern(db, user_id=1, user_name="t")
        edges_after = db.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()
        links_after = db.execute(text("SELECT COUNT(*) FROM term_ontology_link")).scalar_one()
        assert edges_after == edges_before
        assert links_after == links_before
        assert r2["merge"]["terms_merged"] == 0

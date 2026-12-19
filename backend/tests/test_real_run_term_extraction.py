"""真实演练回归：术语定向抽取须以中文主名 + 英文别名双 surface 命中英文原文。

缺陷背景：M14 将术语主名称统一为中文后，_load_terms_for_extraction 仅以中文
canonical 作为 surface，去英文条令原文做正则匹配必然 0 命中。修复后需同时
纳入 label_en，并在英文段落上真正命中。
"""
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


@pytest.fixture()
def db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    migrate(engine)
    seed_all(engine)
    s = sessionmaker(bind=engine)()
    yield s, engine
    s.close()
    engine.dispose()
    Path(path).unlink(missing_ok=True)


def _seed_zh_en_term(s, canonical, label_en):
    from app.infrastructure.repositories import capabilities_repo as repo
    return repo.create_term(s, canonical=canonical, language="zh", definition=None,
                            domain="Activity", classification=0, alts=[], user_id=1,
                            label_en=label_en, workflow_status="confirmed", source="seed")


def test_explicit_chinese_term_includes_english_surface(db):
    from app.domain.services import capabilities_service as svc

    s, _ = db
    _seed_zh_en_term(s, "联合部队", "joint force")
    # 显式传中文主名，应从术语库补全英文别名 surface
    defs = svc._load_terms_for_extraction(s, ["联合部队"], max_clearance=3)
    surfaces = {d["surface"] for d in defs}
    assert "联合部队" in surfaces
    assert any(d["surface"].lower() == "joint force" for d in defs), surfaces
    # 映射到同一 canonical
    assert all(d["canonical"] == "联合部队" for d in defs)


def test_english_surface_hits_english_paragraph(db):
    from app.domain.services import capabilities_service as svc
    import re

    s, _ = db
    _seed_zh_en_term(s, "目标", "objective")
    defs = svc._load_terms_for_extraction(s, ["目标"], max_clearance=3)
    en_surfaces = [d["surface"] for d in defs if not re.search(r"[\u4e00-\u9fff]", d["surface"])]
    assert "objective" in [x.lower() for x in en_surfaces], en_surfaces
    paragraph = "The commander must achieve the objective before the operation ends."
    hits = sum(1 for sf in en_surfaces
               for _ in re.finditer(re.escape(sf), paragraph, re.IGNORECASE))
    assert hits >= 1


def test_full_load_deduplicates_and_includes_english(db):
    from app.domain.services import capabilities_service as svc

    s, _ = db
    _seed_zh_en_term(s, "联合部队指挥官", "joint force commander")
    defs = svc._load_terms_for_extraction(s, [], max_clearance=3)
    pairs = [(d["surface"].lower(), d["canonical"]) for d in defs]
    assert len(pairs) == len(set(pairs)), "surface/canonical 组合不应重复"
    assert any(d["surface"].lower() == "joint force commander" for d in defs)

"""M15 回归：术语对齐字段契约、视图人工修订层、投影叠加。"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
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


def test_alignment_item_exposes_surface_and_target():
    from app.schemas.alignment import AlignmentItem

    item = AlignmentItem(
        id=1, paraId=2, surface="combat power", matchType="existing",
        targetTermId=3, targetCanonical="战斗力", targetDefinition="作战能力",
        targetLabelEn="combat power", confidence=0.92, needsReview=False,
        decision="pending",
    )
    dto = item.model_dump(by_alias=True)
    assert dto["surface"] == "combat power"
    assert dto["targetCanonical"] == "战斗力"
    assert dto["targetDefinition"] == "作战能力"
    assert dto["targetLabelEn"] == "combat power"
    assert "term" not in dto and "candidate" not in dto


def test_view_edit_roundtrip_and_reset(db):
    from app.infrastructure.repositories import view_edit_repo

    s, _ = db
    assert view_edit_repo.load(s, "OV-6c") == {"nodes": [], "edges": []}
    saved = view_edit_repo.save(
        s, "OV-6c",
        [{"nodeId": "i1", "label": "人工节点", "kind": "manual",
          "group": "手工", "x": 120, "y": 240}],
        [{"source": "i1", "target": "i2", "relation": "manual"}],
        user_id=1,
    )
    assert saved["nodes"][0]["nodeId"] == "i1"
    assert saved["nodes"][0]["x"] == 120
    assert saved["edges"][0]["relation"] == "manual"

    # 同一节点再次保存应覆盖而不是重复插入
    view_edit_repo.save(
        s, "OV-6c", [{"nodeId": "i1", "x": 200, "y": 300}], [], user_id=1
    )
    again = view_edit_repo.load(s, "OV-6c")
    assert len(again["nodes"]) == 1
    assert again["nodes"][0]["x"] == 200

    view_edit_repo.reset(s, "OV-6c")
    assert view_edit_repo.load(s, "OV-6c") == {"nodes": [], "edges": []}


def test_semantic_edit_layer_with_style(db):
    """语义网编辑层用 __semantic__ key 隔离，支持尺寸/颜色持久化与覆盖。"""
    from app.infrastructure.repositories import view_edit_repo

    s, _ = db
    key = "__semantic__"
    assert view_edit_repo.load(s, key) == {"nodes": [], "edges": []}
    view_edit_repo.save(
        s, key,
        [{"nodeId": "o:12", "label": "机动", "kind": "ontology", "x": 310, "y": 220,
          "size": 16, "color": "#ff4d4f"},
         {"nodeId": "manual:abc", "label": "手工点", "kind": "manual", "x": 100, "y": 90}],
        [{"source": "o:12", "target": "manual:abc", "relation": "manual"}],
        user_id=1,
    )
    got = view_edit_repo.load(s, key)
    assert len(got["nodes"]) == 2
    sem = next(n for n in got["nodes"] if n["nodeId"] == "o:12")
    assert sem["size"] == 16 and sem["color"] == "#ff4d4f"
    assert sem["label"] == "机动"
    assert got["edges"][0]["relation"] == "manual"
    # 与视图 key 隔离
    assert view_edit_repo.load(s, "OV-6c") == {"nodes": [], "edges": []}
    view_edit_repo.reset(s, key)
    assert view_edit_repo.load(s, key) == {"nodes": [], "edges": []}


def test_projection_applies_edit_layer():
    from app.domain.services import projection_service as ps

    data = {
        "nodes": [
            {"id": "a", "label": "A", "group": "g"},
            {"id": "b", "label": "B", "group": "g"},
        ],
        "links": [{"source": "a", "target": "b", "relation": "next"}],
    }
    edits = {
        "nodes": [
            {"nodeId": "a", "label": "改后A", "x": 12, "y": 34, "deleted": False},
            {"nodeId": "b", "deleted": True, "x": 0, "y": 0},
            {"nodeId": "c", "label": "新增C", "kind": "manual", "x": 50, "y": 60},
        ],
        "edges": [
            {"source": "a", "target": "c", "relation": "manual", "deleted": False},
            {"source": "a", "target": "b", "relation": "next", "deleted": True},
        ],
    }
    out = ps._apply_edits(data, edits)
    ids = {n["id"] for n in out["nodes"]}
    assert ids == {"a", "c"}
    assert out["nodes"][0]["label"] == "改后A"
    assert out["nodes"][0]["x"] == 12
    assert any(n["id"] == "c" and n.get("manual") for n in out["nodes"])
    assert out["links"] == [{"source": "a", "target": "c",
                             "relation": "manual", "manual": True}]
    assert out["edited"] is True

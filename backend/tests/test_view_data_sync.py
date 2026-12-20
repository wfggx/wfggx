"""视图编辑 → 实例数据本体同步服务 + 节点绑定映射单测。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.migrate import migrate  # noqa: E402
from app.domain.services import view_data_sync as sync  # noqa: E402
from app.infrastructure.repositories import view_binding_repo as bindings  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "data_sync_test.db"
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    migrate(engine)
    s = sessionmaker(bind=engine)()
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,label_en,layer,created_at) "
                   "VALUES(1,'T-1','kg:T-1','原本体','Old Onto','L1','2026-01-01')"))
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,label_en,source_channel,created_at,updated_at) "
                   "VALUES(1,1,'原实例','Old Inst','llm','2026-01-01','2026-01-01')"))
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "
                   "VALUES(2,1,'第二实例','llm','2026-01-01','2026-01-01')"))
    s.execute(text("INSERT INTO term(id,source,canonical,label_en,created_at,updated_at) "
                   "VALUES(1,'seed','原术语','Old Term','2026-01-01','2026-01-01')"))
    s.commit()
    yield s
    s.close()
    engine.dispose()


def test_intrinsic_parse():
    assert bindings.parse_intrinsic("i1") == ("instance", 1)
    assert bindings.parse_intrinsic("i:2") == ("instance", 2)
    assert bindings.parse_intrinsic("o:3") == ("ontology", 3)
    assert bindings.parse_intrinsic("t:4") == ("term", 4)
    assert bindings.parse_intrinsic("row:情报") is None


def test_bind_and_resolve(db):
    assert bindings.object_exists(db, "instance", 1)
    assert not bindings.object_exists(db, "instance", 999)
    bindings.bind(db, "CV-5", "row:情报", "instance", 1, "原实例", 1)
    r = bindings.resolve(db, "CV-5", "row:情报")
    assert r["objectType"] == "instance" and r["objectId"] == 1
    assert r["source"] == "binding"
    db.commit()
    assert len(bindings.load(db, "CV-5")) == 1
    assert bindings.unbind(db, "CV-5", "row:情报")
    db.commit()
    assert bindings.resolve(db, "CV-5", "row:情报") is None


def test_intrinsic_node_rename_writes_instance(db):
    nodes = [{"nodeId": "i1", "label": "新实例名", "x": 1, "y": 1}]
    rep = sync.sync_edits(db, "OV-5b", nodes, [], 1)
    db.commit()
    assert any(w["nodeId"] == "i1" and w["objectType"] == "instance" for w in rep.nodes_written)
    label = db.execute(text("SELECT label FROM instance WHERE id=1")).scalar()
    assert label == "新实例名"


def test_bound_header_rename_writes_instance_and_en(db):
    bindings.bind(db, "CV-5", "row:情报", "instance", 1, "原实例", 1)
    db.commit()
    nodes = [{"nodeId": "row:情报", "label": "情报(改)", "labelEn": "INTEL", "x": 0, "y": 0}]
    rep = sync.sync_edits(db, "CV-5", nodes, [], 1)
    db.commit()
    assert any(w["nodeId"] == "row:情报" for w in rep.nodes_written)
    row = db.execute(text("SELECT label,label_en FROM instance WHERE id=1")).first()
    assert row[0] == "情报(改)" and row[1] == "INTEL"


def test_unbound_node_skipped(db):
    nodes = [{"nodeId": "manual:x", "label": "手工", "x": 0, "y": 0}]
    rep = sync.sync_edits(db, "OV-5b", nodes, [], 1)
    assert "manual:x" in rep.skipped_unbound
    assert not rep.nodes_written


def test_ontology_and_term_rename(db):
    nodes = [
        {"nodeId": "o:1", "label": "新本体", "x": 0, "y": 0},
        {"nodeId": "t:1", "label": "新术语", "x": 0, "y": 0},
    ]
    sync.sync_edits(db, "__semantic__", nodes, [], 1)
    db.commit()
    assert db.execute(text("SELECT label_zh FROM ontology_node WHERE id=1")).scalar() == "新本体"
    assert db.execute(text("SELECT canonical FROM term WHERE id=1")).scalar() == "新术语"


def test_relation_writeback(db):
    bindings.bind(db, "__semantic__", "i:1", "instance", 1, None, 1)
    bindings.bind(db, "__semantic__", "i:2", "instance", 2, None, 1)
    db.commit()
    edges = [{"source": "i:1", "target": "i:2", "relation": "manual", "deleted": False}]
    rep = sync.sync_edits(db, "__semantic__", [], edges, 1)
    db.commit()
    assert len(rep.edges_written) == 1
    row = db.execute(text("SELECT source_id,target_id,deleted FROM instance_relation_edit")).first()
    assert row[0] == 1 and row[1] == 2 and row[2] == 0


def test_relation_delete_writeback(db):
    bindings.bind(db, "__semantic__", "i:1", "instance", 1, None, 1)
    bindings.bind(db, "__semantic__", "i:2", "instance", 2, None, 1)
    db.execute(text("INSERT INTO instance_relation_edit(view_code,source_id,target_id,relation_code,deleted,created_at) "
                    "VALUES('__semantic__',1,2,'manual',0,'2026-01-01')"))
    db.commit()
    edges = [{"source": "i:1", "target": "i:2", "relation": "manual", "deleted": True}]
    sync.sync_edits(db, "__semantic__", [], edges, 1)
    db.commit()
    deleted = db.execute(text("SELECT deleted FROM instance_relation_edit WHERE source_id=1 AND target_id=2")).scalar()
    assert deleted == 1

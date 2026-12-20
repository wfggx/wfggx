"""视图/语义网编辑「实例数据校核」闸门单测。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.errors import ContractViolationError  # noqa: E402
from app.db.migrate import migrate  # noqa: E402
from app.domain.services import view_edit_validation as vad  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "edit_validation_test.db"
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    migrate(engine)
    s = sessionmaker(bind=engine)()
    # 造最小真实数据（补齐 NOT NULL 列）
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,layer,created_at) "
                   "VALUES(1,'T-1','kg:T-1','测试本体','L1','2026-01-01')"))
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "
                   "VALUES(1,1,'测试实例','llm','2026-01-01','2026-01-01')"))
    s.execute(text("INSERT INTO term(id,source,canonical,created_at,updated_at) "
                   "VALUES(1,'seed','测试术语','2026-01-01','2026-01-01')"))
    s.execute(text("INSERT INTO domain_ontology_task(task_code,level,title_zh,title_en,created_at,updated_at) "
                   "VALUES('9.9',1,'测试任务','Test Task','2026-01-01','2026-01-01')"))
    s.commit()
    yield s
    s.close()
    engine.dispose()


def _node(nid, **kw):
    d = {"nodeId": nid, "x": 10, "y": 20, "label": kw.pop("label", nid)}
    d.update(kw)
    return d


def test_valid_demo_edits_pass(db):
    nodes = [_node("a1"), _node("a2"), _node("manual:x1", label="手工节点")]
    edges = [{"source": "a1", "target": "a2", "relation": "data_flow"}]
    res = vad.validate_edits(db, nodes, edges)
    assert res.conforms, [v.message_zh for v in res.violations]


def test_valid_real_refs_pass(db):
    nodes = [_node("i1"), _node("i:1"), _node("o:1"), _node("t:1"), _node("task:9.9")]
    res = vad.validate_edits(db, nodes, [])
    assert res.conforms, [v.message_zh for v in res.violations]


def test_missing_instance_rejected(db):
    nodes = [_node("i99999")]
    res = vad.validate_edits(db, nodes, [])
    assert not res.conforms
    assert any(v.rule == "V5" and "实例不存在" in v.message_zh for v in res.violations)


def test_missing_task_rejected(db):
    nodes = [_node("task:99.99")]
    res = vad.validate_edits(db, nodes, [])
    assert not res.conforms
    assert any(v.rule == "V5" and "任务不存在" in v.message_zh for v in res.violations)


def test_self_loop_rejected(db):
    nodes = [_node("a1")]
    edges = [{"source": "a1", "target": "a1"}]
    res = vad.validate_edits(db, nodes, edges)
    assert not res.conforms
    assert any(v.rule == "V2" for v in res.violations)


def test_dangling_edge_rejected(db):
    nodes = [_node("a1")]
    edges = [{"source": "a1", "target": "ghost"}]
    res = vad.validate_edits(db, nodes, edges)
    assert not res.conforms
    assert any(v.rule == "V3" for v in res.violations)


def test_deleted_node_referenced_rejected(db):
    nodes = [_node("a1", deleted=True), _node("a2")]
    edges = [{"source": "a1", "target": "a2"}]
    res = vad.validate_edits(db, nodes, edges)
    assert not res.conforms
    assert any(v.rule == "V4" for v in res.violations)


def test_bad_coordinate_rejected(db):
    nodes = [_node("a1", x="abc")]
    res = vad.validate_edits(db, nodes, [])
    assert not res.conforms
    assert any(v.rule == "V1" for v in res.violations)


def test_manual_node_without_label_rejected(db):
    nodes = [_node("manual:x", label="")]
    res = vad.validate_edits(db, nodes, [])
    assert not res.conforms
    assert any(v.rule == "V6" for v in res.violations)


def test_validate_or_raise(db):
    with pytest.raises(ContractViolationError) as ei:
        vad.validate_or_raise(db, [_node("i88888")], [])
    assert ei.value.code == 42200
    assert ei.value.violations


def _bind(db, view_code, node_id, object_type, object_id):
    db.execute(text(
        "INSERT INTO view_node_binding(view_code,node_id,object_type,object_id,object_label,"
        "created_at,updated_at) VALUES(:c,:n,:ot,:oid,:ol,:ca,:ua)"
    ), {"c": view_code, "n": node_id, "ot": object_type, "oid": object_id,
        "ol": "测试", "ca": "2026-01-01", "ua": "2026-01-01"})
    db.commit()


def test_unbound_node_rejected_when_view_code_given(db):
    res = vad.validate_edits(db, [_node("row:任务")], [], "CV-5")
    assert not res.conforms
    assert any(v.rule == "V10" for v in res.violations)


def test_bound_instance_passes_with_warnings(db):
    _bind(db, "CV-5", "row:任务", "instance", 1)
    nodes = [_node("row:任务", label="测试实例", labelEn="Test", definition="定义")]
    res = vad.validate_edits(db, nodes, [], "CV-5")
    assert res.conforms, [v.message_zh for v in res.violations]
    assert any(v.rule == "V8" and v.severity == "warning" for v in res.violations)  # 无证据


def test_duplicate_label_different_instance_rejected(db):
    db.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "
                    "VALUES(2,1,'测试实例','llm','2026-01-01','2026-01-01')"))
    db.commit()
    _bind(db, "CV-5", "row:a", "instance", 1)
    _bind(db, "CV-5", "row:b", "instance", 2)
    nodes = [_node("row:a", label="测试实例", labelEn="A", definition="A"),
             _node("row:b", label="测试实例", labelEn="B", definition="B")]
    res = vad.validate_edits(db, nodes, [], "CV-5")
    assert not res.conforms
    assert any(v.rule == "V9" for v in res.violations)


def test_invalid_edge_endpoint_pair_is_warning(db):
    _bind(db, "CV-5", "row:t", "term", 1)
    nodes = [_node("row:t", label="测试术语"), _node("task:9.9", label="测试任务")]
    edges = [{"source": "row:t", "target": "task:9.9", "relation": "manual"}]
    res = vad.validate_edits(db, nodes, edges, "CV-5")
    assert res.conforms
    assert any(v.rule == "V9" and v.severity == "warning" for v in res.violations)


def test_cross_version_property_mismatch_is_warning(db):
    db.execute(text("INSERT INTO document(id,title,doc_no,revision_no,file_hash,fmt,created_at,updated_at) "
                    "VALUES(1,'条令','FM 1-1','REV-A','hash-1','txt','2026-01-01','2026-01-01')"))
    db.execute(text("INSERT INTO document_version(id,document_id,version_no,version_type,created_at) "
                    "VALUES(1,1,1,'original','2026-01-01')"))
    db.execute(text("UPDATE instance SET version_id=1,label_en='EN-A',definition='定义A' WHERE id=1"))
    db.execute(text("INSERT INTO instance(id,ontology_node_id,label,label_en,definition,version_id,"
                    "source_channel,created_at,updated_at) "
                    "VALUES(3,1,'测试实例','EN-B','定义B',1,'llm','2026-01-01','2026-01-01')"))
    db.commit()
    _bind(db, "CV-5", "row:a", "instance", 1)
    nodes = [_node("row:a", label="测试实例", labelEn="EN-A", definition="定义A")]
    res = vad.validate_edits(db, nodes, [], "CV-5")
    assert res.conforms
    assert any(v.rule == "V11" and v.severity == "warning" for v in res.violations)

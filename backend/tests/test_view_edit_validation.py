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

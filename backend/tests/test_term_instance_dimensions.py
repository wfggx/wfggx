"""回归：术语实例保存时从 term_id 反查真实领域/本体节点/视图补齐归属。

缺陷背景：_assign_term_views_domains 原读 payload['domain']，而术语抽取 payload
只含 term_id，导致领域与本体节点挂接永远缺失。修复后从 term.domain 与
term_ontology_link 反查真实语义关联。
"""
import os
import sys
import tempfile
import json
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


def test_assign_term_dimensions_from_term_id(db):
    from app.domain.services import capabilities_service as svc

    s, _ = db
    # 造一个带领域与本体映射的术语
    tid = s.execute(text(
        "INSERT INTO term(source,canonical,language,domain,classification,workflow_status,created_at,updated_at) "
        "VALUES('seed','测试术语','zh','Rule',0,'confirmed',datetime('now'),datetime('now'))"
    )).lastrowid
    nid = s.execute(text("SELECT id FROM ontology_node WHERE layer='L0' LIMIT 1")).scalar_one()
    s.execute(text(
        "INSERT INTO term_ontology_link(term_id,ontology_node_id,link_type,created_by,created_at) "
        "VALUES(:t,:n,'realizes',1,datetime('now'))"), {"t": tid, "n": nid})
    s.commit()

    # 造实例
    iid = s.execute(text(
        "INSERT INTO instance(ontology_node_id,label,layer,source_channel,confidence,review_status,"
        "classification,lifecycle_state,created_at,updated_at) "
        "VALUES(:n,'测试术语','L1','llm',0.9,'approved',0,'approved',datetime('now'),datetime('now'))"),
        {"n": nid}).lastrowid
    s.commit()

    # 术语抽取 payload 只有 term_id（无 domain）—— 这是触发缺陷的关键
    result = {"payload_json": json.dumps({"label": "测试术语", "term_id": tid})}
    svc._assign_term_views_domains(s, iid, result)
    s.commit()

    dom = [r[0] for r in s.execute(text(
        "SELECT domain_group FROM instance_domain WHERE instance_id=:i"), {"i": iid})]
    nodes = [r[0] for r in s.execute(text(
        "SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": iid})]
    views = [r[0] for r in s.execute(text(
        "SELECT view_code FROM instance_view WHERE instance_id=:i"), {"i": iid})]

    assert "Rule" in dom
    assert nid in nodes
    assert "AV-2" in views

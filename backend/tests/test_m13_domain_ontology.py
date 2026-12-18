"""M13 回归：任务领域本体 → 抽取核对 → 复核提升任务维。"""
import json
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


def _now() -> str:
    return "2026-01-01T00:00:00+00:00"


def test_domain_ontology_build_and_check(db):
    from app.domain.services import domain_ontology_service as svc

    s, _ = db
    built = svc.rebuild(s, user_id=1, user_name="tester")
    assert built["tasks"] > 0, built
    stats = svc.stats(s)
    assert stats["tasks"] == built["tasks"]
    assert stats["edges"]["TASK_SUBTASK"] > 0
    assert stats["edges"]["TASK_FOUNDATION"] > 0

    code = "1.1.1"
    detail = svc.task_detail(s, code)
    assert detail["task"]["task_code"] == code
    assert detail["elements"], "任务应有七要素期望"

    full = svc.check_candidate(s, task_code=code,
                               semantic_roles=[e["semantic_role"] for e in detail["elements"]])
    assert full["conforms"] is True and full["coverage"] == 1.0

    partial = svc.check_candidate(s, task_code=code, semantic_roles=["SR-99"])
    assert partial["conforms"] is False and partial["missingRoles"]

    unknown = svc.check_candidate(s, task_code="999.999", semantic_roles=[])
    assert unknown["status"] == "unknown_task"


def test_promote_writes_task_dimension(db):
    """复核提升必须写入 instance_task / instance_view / instance_domain。"""
    from app.domain.services import domain_ontology_service as svc
    from app.domain.services import review_service

    s, _ = db
    svc.rebuild(s, user_id=1, user_name="tester")
    now = _now()
    s.execute(text(
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "
        "VALUES('domain-test','h','txt',0,:n,:n,NULL)"), {"n": now})
    s.execute(text(
        "INSERT INTO document_version(document_id,version_no,version_type,created_at) "
        "VALUES(1,1,'original',:n)"), {"n": now})
    pid = s.execute(text(
        "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,char_end,created_at,updated_at) "
        "VALUES(1,1,0,1,'ART 1.1.1 test',0,14,:n,:n)"), {"n": now}).lastrowid
    jid = s.execute(text(
        "INSERT INTO extraction_job(document_id,version_id,status,idempotency_key,created_at) "
        "VALUES(1,1,'done','m13-test',:n)"), {"n": now}).lastrowid
    payload = {
        "label": "ART 1.1.1 TEST TASK INSTANCE",
        "semantic_roles": ["SR-01", "SR-02"],
        "ontology_node_id": 1,
        "taskCode": "1.1.1",
        "domainCheck": {
            "taskCode": "1.1.1", "expectedRoles": ["SR-01", "SR-02"],
            "observedRoles": ["SR-01", "SR-02"], "missingRoles": [],
            "coverage": 1.0, "conforms": True,
        },
    }
    rid = s.execute(text(
        "INSERT INTO extraction_result(job_id,para_id,source_channel,provider,confidence,"
        "payload_json,conforms,created_at) VALUES(:j,:p,'llm','rule',0.8,:pl,1,:n)"),
        {"j": jid, "p": pid, "pl": json.dumps(payload, ensure_ascii=False), "n": now}).lastrowid
    s.execute(text(
        "INSERT INTO evidence(result_id,paragraph_id,quote,char_start,char_end,page_no,created_at) "
        "VALUES(:r,:p,'ART 1.1.1',0,9,1,:n)"), {"r": rid, "p": pid, "n": now})
    s.commit()

    iid = review_service.promote_result(
        s, {"id": rid, "payload_json": json.dumps(payload, ensure_ascii=False)},
        classification=0, version_id=None)
    s.commit()

    tasks = [r[0] for r in s.execute(text(
        "SELECT task_code FROM instance_task WHERE instance_id=:i"), {"i": iid}).all()]
    assert "1.1.1" in tasks, tasks
    views = [r[0] for r in s.execute(text(
        "SELECT view_code FROM instance_view WHERE instance_id=:i"), {"i": iid}).all()]
    assert "OV-5a" in views, views
    groups = [r[0] for r in s.execute(text(
        "SELECT domain_group FROM instance_domain WHERE instance_id=:i"), {"i": iid}).all()]
    assert groups, "任务映射应产出领域归属"
    nodes = [r[0] for r in s.execute(text(
        "SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": iid}).all()]
    art_node = s.execute(text(
        "SELECT id FROM ontology_node WHERE code='ART-1.1.1'")).scalar_one()
    assert art_node in nodes, (art_node, nodes)

"""M6 单测：裁剪六步/12 项 manifest/密级二次裁剪 + 影响分析闭包遍历。"""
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
    Session = sessionmaker(bind=engine)
    s = Session()
    yield s, engine
    s.close()
    engine.dispose()
    Path(path).unlink(missing_ok=True)


def _seed_one_instance(s):
    """手动造一个带证据/归属/生命周期的实例。"""
    now = "2026-01-01T00:00:00+00:00"
    s.execute(text(
        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,created_at,updated_at) "
        "VALUES('u','U','x','analyst',3,1,:n,:n)"), {"n": now})
    did = s.execute(text(
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "
        "VALUES('d','hash-test-m6','txt',1,:n,:n,NULL)"), {"n": now}).lastrowid
    vid = s.execute(text(
        "INSERT INTO document_version(document_id,version_no,version_type,created_at) "
        "VALUES(:d,1,'original',:n)"), {"d": did, "n": now}).lastrowid
    pid = s.execute(text(
        "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,char_end,created_at,updated_at) "
        "VALUES(:d,:v,0,1,'测试段落',0,4,:n,:n)"), {"d": did, "v": vid, "n": now}).lastrowid
    iid = s.execute(text(
        "INSERT INTO instance(ontology_node_id,label,layer,source_channel,review_status,classification,"
        "lifecycle_state,version_id,created_at,updated_at) "
        "VALUES(1,'指挥官协调','L1','llm','approved',1,'approved',:v,:n,:n)"),
        {"v": vid, "n": now}).lastrowid
    s.execute(text("INSERT INTO instance_view(instance_id,view_code) VALUES(:i,'AV-1')"), {"i": iid})
    s.execute(text("INSERT INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,1)"), {"i": iid})
    eid = s.execute(text(
        "INSERT INTO evidence(paragraph_id,quote,page_no,char_start,char_end,created_at) "
        "VALUES(:p,'测试',1,0,2,:n)"), {"p": pid, "n": now}).lastrowid
    s.execute(text("INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"), {"i": iid, "e": eid})
    s.execute(text(
        "INSERT INTO knowledge_lifecycle(target_type,target_id,knowledge_status,created_at,updated_at) "
        "VALUES('instance',:i,'approved',:n,:n)"), {"i": iid, "n": now})
    s.commit()
    return iid


def test_preview_and_manifest_12(db):
    from app.domain.services import subset_service
    s, _ = db
    _seed_one_instance(s)
    prev = subset_service.preview(s, {"viewCodes": ["AV-1"], "maxClearance": 3})
    assert prev["instanceCount"] >= 1
    assert prev["viewCount"] >= 1
    assert prev["evidenceCount"] >= 1

    row = subset_service.create(s, name="测试裁剪", owner_id=1, user_name="u",
                                filters={"viewCodes": ["AV-1"], "maxClearance": 3}, publish=False)
    assert row["completeness"] == 12
    assert row["status"] == "draft"
    s.commit()


def test_publish_gate_blocks_when_incomplete(db):
    from app.core.errors import ContractViolationError
    from app.infrastructure.repositories import subset_repo
    s, _ = db
    now = "2026-01-01T00:00:00+00:00"
    s.execute(text(
        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,created_at,updated_at) "
        "VALUES('u2','U','x','engineer',3,1,:n,:n)"), {"n": now})
    s.commit()
    manifest = {"ontology": {}, "instances": []}  # 缺 10 项
    with pytest.raises(ContractViolationError):
        subset_repo.create(s, name="残缺", owner_id=1, filters={},
                           manifest=manifest, classification=0, publish=True)
    s.rollback()


def test_export_secondary_clearance_filter(db):
    from app.domain.services import subset_service
    s, _ = db
    _seed_one_instance(s)
    row = subset_service.create(s, name="低密级包", owner_id=1, user_name="u",
                                filters={"maxClearance": 1}, publish=True)
    s.commit()
    manifest = subset_service.export(s, row["id"], recipient_clearance=1,
                                     user_id=1, user_name="u", creator_clearance=3)
    assert all(x["classification"] <= 1 for x in manifest["instances"])
    assert manifest["exportMeta"]["recipientClearance"] == 1
    s.commit()


def test_export_higher_clearance_denied(db):
    from app.core.errors import ForbiddenError
    from app.domain.services import subset_service
    s, _ = db
    _seed_one_instance(s)
    row = subset_service.create(s, name="包", owner_id=1, user_name="u",
                                filters={"maxClearance": 1}, publish=True)
    s.commit()
    with pytest.raises(ForbiddenError):
        subset_service.export(s, row["id"], recipient_clearance=3,
                              user_id=1, user_name="u", creator_clearance=1)
    s.rollback()


def test_impact_analyze_on_instance(db):
    from app.domain.services import impact_service
    s, _ = db
    iid = _seed_one_instance(s)
    res = impact_service.analyze(s, target_type="instance", target_id=iid, depth=2,
                                 max_clearance=3, created_by=1)
    assert res["analysisId"] > 0
    assert res["affectedInstances"] >= 1
    assert "AV-1" in res["affectedViews"]
    assert any(n["nid"] == 1 for n in res["nodes"])
    s.commit()


def test_impact_depth_guard(db):
    from app.core.errors import BadRequestError
    from app.domain.services import impact_service
    s, _ = db
    with pytest.raises(BadRequestError):
        impact_service.analyze(s, target_type="ontology_node", target_id=1, depth=6,
                               max_clearance=3, created_by=1)

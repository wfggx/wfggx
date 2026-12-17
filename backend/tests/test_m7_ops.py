"""M7 单测：指标树北极星 / 审计查询密级过滤 / 快照落库。"""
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


def _seed_instances(s):
    now = "2026-01-01T00:00:00+00:00"
    s.execute(text(
        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,created_at,updated_at) "
        "VALUES('u','U','x','admin',3,1,:n,:n)"), {"n": now})
    s.execute(text(
        "INSERT INTO audit_log(actor_id,actor_name,action,resource_type,resource_id,clearance,created_at) "
        "VALUES(1,'u','import','document','1',1,:n)"), {"n": now})
    s.execute(text(
        "INSERT INTO audit_log(actor_id,actor_name,action,resource_type,resource_id,clearance,created_at) "
        "VALUES(1,'u','export','subset','1',3,:n)"), {"n": now})
    s.commit()


def test_metrics_north_star_counts_only_traceable_published(db):
    from app.domain.services import ops_service
    s, _ = db
    _seed_instances(s)
    m = ops_service.metrics(s, max_clearance=3)
    assert m["northStar"] == 0  # 无可追溯已发布实例
    assert m["northStarLabel"] == "可追溯已发布知识条数"
    assert "documents" in m["scale"] and "gatePassRate" in m["quality"]


def test_metrics_clearance_filter(db):
    from app.domain.services import ops_service
    s, _ = db
    _seed_instances(s)
    now = "2026-01-01T00:00:00+00:00"
    s.execute(text(
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "
        "VALUES('low','h1','txt',1,:n,:n,NULL)"), {"n": now})
    s.execute(text(
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "
        "VALUES('high','h2','txt',3,:n,:n,NULL)"), {"n": now})
    s.commit()
    low = ops_service.metrics(s, max_clearance=1)
    high = ops_service.metrics(s, max_clearance=3)
    assert low["scale"]["documents"] == 1
    assert high["scale"]["documents"] == 2


def test_audit_query_clearance_filter(db):
    from app.domain.services import ops_service
    s, _ = db
    _seed_instances(s)
    low = ops_service.audit_query(s, max_clearance=1, page=1, limit=10)
    assert low["total"] == 1  # 只看 clearance<=1
    assert low["items"][0]["action"] == "import"
    high = ops_service.audit_query(s, max_clearance=3, page=1, limit=10)
    assert high["total"] == 2


def test_audit_query_action_filter(db):
    from app.domain.services import ops_service
    s, _ = db
    _seed_instances(s)
    r = ops_service.audit_query(s, max_clearance=3, page=1, limit=10, action="export")
    assert r["total"] == 1 and r["items"][0]["action"] == "export"


def test_snapshot_persisted(db):
    from app.domain.services import ops_service
    s, _ = db
    _seed_instances(s)
    out = ops_service.snapshot(s, "global", 3)
    s.commit()
    snaps = ops_service.list_snapshots(s, "global", 10)
    assert any(x["id"] == out["id"] for x in snaps)
    assert snaps[0]["stats"]["northStarLabel"] == "可追溯已发布知识条数"

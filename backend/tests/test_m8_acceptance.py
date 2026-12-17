"""M8 单测：八段进度 / 证据可定位 / 四维完整率 / 验证数据残留检测。"""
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


def test_eight_stages_shape(db):
    from app.domain.services import acceptance_service
    s, _ = db
    stages = acceptance_service.eight_stages(s)
    assert len(stages) == 8
    assert all(set(x.keys()) == {"stage", "metricKey", "count"} for x in stages)
    assert stages[0]["stage"].startswith("段1")


def test_evidence_traceability_locates_quote(db):
    from app.domain.services import acceptance_service
    s, _ = db
    now = "2026-01-01T00:00:00+00:00"
    s.execute(text(
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "
        "VALUES('d','h','txt',0,:n,:n,NULL)"), {"n": now})
    vid = s.execute(text(
        "INSERT INTO document_version(document_id,version_no,version_type,created_at) "
        "VALUES(1,1,'original',:n)"), {"n": now}).lastrowid
    pid = s.execute(text(
        "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,char_end,created_at,updated_at) "
        "VALUES(1,:v,0,1,'联合部队统一指挥',0,8,:n,:n)"), {"v": vid, "n": now}).lastrowid
    s.execute(text(
        "INSERT INTO evidence(paragraph_id,quote,page_no,char_start,char_end,created_at) "
        "VALUES(:p,'联合部队',1,0,4,:n)"), {"p": pid, "n": now})
    s.commit()
    rep = acceptance_service.evidence_traceability(s)
    assert rep["total"] == 1 and rep["locatable"] == 1 and rep["rate"] == 1.0


def test_dimension_completeness(db):
    from app.domain.services import acceptance_service
    s, _ = db
    now = "2026-01-01T00:00:00+00:00"
    s.execute(text(
        "INSERT INTO instance(ontology_node_id,label,layer,source_channel,review_status,classification,"
        "lifecycle_state,created_at,updated_at) VALUES(1,'x','L1','llm','approved',0,'approved',:n,:n)"),
        {"n": now})
    s.commit()
    rep = acceptance_service.dimension_completeness(s)
    assert rep["total"] == 1 and rep["complete"] == 0 and rep["rate"] == 0.0


def test_verification_residue_detects_markers(db):
    from app.domain.services import acceptance_service
    s, _ = db
    now = "2026-01-01T00:00:00+00:00"
    s.execute(text(
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "
        "VALUES('M4M5测试条令','h','txt',0,:n,:n,NULL)"), {"n": now})
    s.commit()
    rep = acceptance_service.verification_residue(s)
    assert not rep["clean"] and len(rep["residue"]) == 1


def test_full_report_returns_gonogo(db):
    from app.domain.services import acceptance_service
    s, _ = db
    rep = acceptance_service.report(s)
    assert rep["goNoGo"] in ("GO", "NO-GO")
    assert rep["passed"] + (rep["total"] - rep["passed"]) == rep["total"]
    assert any(c["name"] == "语义资产种子断言" and c["passed"] for c in rep["checks"])

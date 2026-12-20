"""实例范围过滤与重复/冲突检测单测。"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.migrate import migrate  # noqa: E402
from app.domain.services import instance_dedup_service as dedup  # noqa: E402
from app.infrastructure.repositories import instance_repo  # noqa: E402


def _db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'dedup.db'}",
                           connect_args={"check_same_thread": False})
    migrate(engine)
    s = sessionmaker(bind=engine)()
    s.execute(text("INSERT INTO document(id,title,doc_no,file_hash,fmt,created_at,updated_at) "
                   "VALUES(1,'条令A','FM 1-1','h1','txt','2026-01-01','2026-01-01')"))
    s.execute(text("INSERT INTO document_version(id,document_id,version_no,version_type,created_at) "
                   "VALUES(1,1,1,'original','2026-01-01')"))
    s.execute(text("INSERT INTO paragraph(id,document_id,version_id,para_index,page_no,text,"
                   "char_start,char_end,created_at,updated_at) "
                   "VALUES(1,1,1,1,1,'测试段落',0,4,'2026-01-01','2026-01-01')"))
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,layer,created_at) "
                   "VALUES(1,'T-1','kg:T-1','本体一','L1','2026-01-01')"))
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,layer,created_at) "
                   "VALUES(2,'T-2','kg:T-2','本体二','L1','2026-01-01')"))
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "
                   "VALUES(1,1,'空中机动','llm','2026-01-01','2026-01-01')"))
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "
                   "VALUES(2,1,'空中机动','llm','2026-01-01','2026-01-01')"))
    s.commit()
    return s, engine


def test_scan_and_merge_duplicate(tmp_path):
    db, engine = _db(tmp_path)
    try:
        for eid in (1, 2):
            db.execute(text(
                "INSERT INTO evidence(id,paragraph_id,quote,char_start,char_end,page_no,created_at) "
                "VALUES(:i,1,'证据',0,2,1,'2026-01-01')"), {"i": eid})
            db.execute(text(
                "INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"),
                {"i": 1, "e": eid})
            db.execute(text(
                "INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"),
                {"i": 2, "e": eid})
        db.commit()
        scanned = dedup.scan(db, max_clearance=3, user_id=1)
        assert scanned["scanned"] == 2
        items = dedup.list_candidates(db)["items"]
        assert items and items[0]["type"] == "duplicate"
        assert items[0]["evidence_overlap"] == 2
        dedup.decide(db, int(items[0]["id"]), decision="merge", user_id=1, user_name="admin")
        assert db.execute(text("SELECT deleted_at FROM instance WHERE id=2")).scalar_one()
        assert db.execute(text("SELECT COUNT(*) FROM instance_evidence WHERE instance_id=2")).scalar_one() == 0
        assert db.execute(text("SELECT COUNT(*) FROM instance_evidence WHERE instance_id=1")).scalar_one() == 2
    finally:
        db.close(); engine.dispose()


def test_scan_conflict_different_ontology(tmp_path):
    db, engine = _db(tmp_path)
    try:
        db.execute(text("UPDATE instance SET ontology_node_id=2 WHERE id=2"))
        db.execute(text(
            "INSERT INTO evidence(id,paragraph_id,quote,char_start,char_end,page_no,created_at) "
            "VALUES(1,1,'证据',0,2,1,'2026-01-01')"))
        for iid in (1, 2):
            db.execute(text(
                "INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,1)"), {"i": iid})
        db.commit()
        dedup.scan(db, max_clearance=3, user_id=1)
        items = dedup.list_candidates(db)["items"]
        assert items and items[0]["type"] == "conflict"
    finally:
        db.close(); engine.dispose()


def test_document_scope_filter(tmp_path):
    db, engine = _db(tmp_path)
    try:
        db.execute(text("UPDATE instance SET version_id=1 WHERE id=1"))
        db.commit()
        rows, total = instance_repo.search(db, max_clearance=3, view_code=None, node_id=None,
                                           domain_group=None, task_code=None, q=None,
                                           review_status=None, lifecycle_state=None,
                                           document_id=1, limit=50, offset=0)
        assert total == 1 and rows[0]["id"] == 1 and rows[0]["document_title"] == "条令A"
        _, total2 = instance_repo.search(db, max_clearance=3, view_code=None, node_id=None,
                                         domain_group=None, task_code=None, q=None,
                                         review_status=None, lifecycle_state=None,
                                         document_id=999, limit=50, offset=0)
        assert total2 == 0
    finally:
        db.close(); engine.dispose()

"""文档关系（分级/关联/影响）单测。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.errors import ConflictError, NotFoundError  # noqa: E402
from app.db.migrate import migrate  # noqa: E402
from app.domain.services import document_relation_service as rel  # noqa: E402
from app.infrastructure.repositories import document_repo  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'docrel.db'}",
                           connect_args={"check_same_thread": False})
    migrate(engine)
    s = sessionmaker(bind=engine)()
    for i, clr in enumerate((1, 1, 3), start=1):
        s.execute(text(
            "INSERT INTO document(id,title,doc_no,file_hash,fmt,classification,created_at,updated_at) "
            "VALUES(:i,:t,:n,:h,'txt',:c,'2026-01-01','2026-01-01')"),
            {"i": i, "t": f"文档{i}", "n": f"FM {i}", "h": f"h{i}", "c": clr})
    s.commit()
    yield s
    s.close(); engine.dispose()


def test_add_list_and_single_parent(db):
    r = rel.add_relation(db, source_id=1, target_id=2, relation_type="hierarchy",
                         note="父级", user_id=1, user_name="admin", max_clearance=3)
    assert r["id"] > 0
    with pytest.raises(ConflictError):
        rel.add_relation(db, source_id=3, target_id=2, relation_type="hierarchy",
                         note="再挂一个父级", user_id=1, user_name="admin", max_clearance=3)
    items = rel.list_relations(db, document_id=2, max_clearance=3)
    assert len(items) == 1 and items[0]["source_title"] == "文档1"


def test_clearance_filter(db):
    rel.add_relation(db, source_id=1, target_id=3, relation_type="impact",
                     note="影响", user_id=1, user_name="admin", max_clearance=3)
    assert rel.list_relations(db, document_id=1, max_clearance=3)
    assert not rel.list_relations(db, document_id=1, max_clearance=1)
    with pytest.raises(NotFoundError):
        rel.add_relation(db, source_id=1, target_id=3, relation_type="reference",
                         note=None, user_id=1, user_name="admin", max_clearance=1)


def test_delete_impact_and_cascade(db):
    rel.add_relation(db, source_id=1, target_id=2, relation_type="reference",
                     note=None, user_id=1, user_name="admin", max_clearance=3)
    impact = document_repo.count_impact(db, 1)
    assert impact["relatedDocs"] == 1
    document_repo.soft_delete(db, 1)
    db.commit()
    assert not rel.list_relations(db, document_id=2, max_clearance=3)

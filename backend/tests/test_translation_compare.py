"""译文逐段对照仓储单测。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.migrate import migrate  # noqa: E402
from app.infrastructure.repositories.translation_repo import (  # noqa: E402
    compare_segments, upsert_translation,
)


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'transcmp.db'}",
                           connect_args={"check_same_thread": False})
    migrate(engine)
    s = sessionmaker(bind=engine)()
    s.execute(text(
        "INSERT INTO document(id,title,doc_no,file_hash,fmt,classification,created_at,updated_at) "
        "VALUES(1,'条令A','FM 1','h1','txt',0,'2026-01-01','2026-01-01')"))
    s.execute(text(
        "INSERT INTO document_version(id,document_id,version_no,version_type,language,created_at) "
        "VALUES(1,1,1,'original','en','2026-01-01')"))
    for i in (1, 2, 3):
        s.execute(text(
            "INSERT INTO paragraph(id,document_id,version_id,page_no,para_index,text,"
            "char_start,char_end,created_at,updated_at) "
            "VALUES(:i,1,1,1,:i,:t,:cs,:ce,'2026-01-01','2026-01-01')"),
            {"i": i, "t": f"source paragraph {i}", "cs": i * 10, "ce": i * 10 + 9})
    s.commit()
    yield s
    s.close(); engine.dispose()


def test_compare_includes_missing_translation(db):
    items, total = compare_segments(db, 1, "zh", 50, 0, 3)
    assert total == 3 and len(items) == 3
    assert all(it["status"] == "missing" for it in items)
    assert all(it["translatedText"] is None for it in items)
    assert items[0]["sourceText"] == "source paragraph 1"


def test_compare_aligns_by_para_id(db):
    upsert_translation(
        db, document_id=1, version_id=1, para_id=2, source_lang="en", target_lang="zh",
        source_text="source paragraph 2", translated_text="第二段译文", method="rule",
        confidence=0.6, user_id=1,
    )
    db.commit()
    items, total = compare_segments(db, 1, "zh", 50, 0, 3)
    assert total == 3
    by_para = {it["paraId"]: it for it in items}
    assert by_para[2]["translatedText"] == "第二段译文"
    assert by_para[2]["status"] == "draft"
    assert by_para[2]["translationId"] > 0
    assert by_para[1]["status"] == "missing"


def test_compare_language_and_clearance(db):
    upsert_translation(
        db, document_id=1, version_id=1, para_id=1, source_lang="en", target_lang="zh",
        source_text="source paragraph 1", translated_text="译文", method="rule",
        confidence=0.6, user_id=1,
    )
    db.commit()
    zh, _ = compare_segments(db, 1, "zh", 50, 0, 3)
    en, _ = compare_segments(db, 1, "en", 50, 0, 3)
    assert zh[0]["translatedText"] == "译文"
    assert en[0]["status"] == "missing"
    # 文档密级 0，任何 max_clearance 都可见
    assert len(compare_segments(db, 1, "zh", 50, 0, 0)[0]) == 3

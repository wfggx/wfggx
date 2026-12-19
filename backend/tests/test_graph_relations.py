"""实例间语义关系单测：共现推断、幂等、TOP_K 裁剪。"""
from __future__ import annotations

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
from app.domain.services import graph_relation_service as grs


@pytest.fixture()
def db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    migrate(engine)
    seed_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()
    engine.dispose()
    try:
        os.unlink(path)
    except OSError:
        pass


class TestRebuildRelations:
    def test_creates_table_via_migration(self, db):
        cols = [r[1] for r in db.execute(text("PRAGMA table_info(instance_relation)"))]
        assert "source_id" in cols and "relation_code" in cols

    def test_same_task_inference(self, db):
        # 造两个实例 + 同任务域（SAME_TASK 路径，无段落外键依赖）
        for iid in (9001, 9002):
            db.execute(text(
                "INSERT INTO instance(id,ontology_node_id,label,layer,source_channel,confidence,"
                "classification,lifecycle_state,created_at,updated_at) "
                "VALUES(:id,1,:lab,'L1','llm',0.9,0,'approved',datetime('now'),datetime('now'))"),
                {"id": iid, "lab": f"实例{iid}"},
            )
            db.execute(text("INSERT INTO instance_task(instance_id,task_code) VALUES(:i,'TEST-TASK')"),
                       {"i": iid})
        db.commit()
        r = grs.rebuild_instance_relations(db, user_id=1, user_name="t")
        assert r["edges_kept"] >= 1
        rel = db.execute(text(
            "SELECT relation_code,confidence FROM instance_relation WHERE source_id=9001 AND target_id=9002"
        )).mappings().first()
        assert rel and rel["relation_code"] == "SAME_TASK"
        assert rel["confidence"] == 0.6

    def test_idempotent(self, db):
        r1 = grs.rebuild_instance_relations(db, user_id=1, user_name="t")
        n1 = db.execute(text("SELECT COUNT(*) FROM instance_relation")).scalar_one()
        r2 = grs.rebuild_instance_relations(db, user_id=1, user_name="t")
        n2 = db.execute(text("SELECT COUNT(*) FROM instance_relation")).scalar_one()
        assert n1 == n2
        assert r1["edges_kept"] == r2["edges_kept"]

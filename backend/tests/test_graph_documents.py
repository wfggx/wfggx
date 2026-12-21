"""图谱按文档筛选：文档清单 + 节点携带文档标识。"""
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
from app.infrastructure.repositories.graph_repo import graph_data, graph_documents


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


def _make_doc_instance(db, doc_id: int, version_id: int, label: str):
    db.execute(text(
        "INSERT OR IGNORE INTO document(id,title,doc_no,file_hash,fmt,classification,created_at,updated_at) "
        "VALUES(:id,:t,:n,:h,'txt',0,'2026-01-01','2026-01-01')"),
        {"id": doc_id, "t": f"条令{doc_id}", "n": f"FM {doc_id}", "h": f"h{doc_id}"})
    db.execute(text(
        "INSERT OR IGNORE INTO document_version(id,document_id,version_no,version_type,language,created_at) "
        "VALUES(:v,:d,1,'original','en','2026-01-01')"), {"v": version_id, "d": doc_id})
    db.execute(text(
        "INSERT INTO instance(id,ontology_node_id,label,source_channel,confidence,classification,"
        "lifecycle_state,version_id,created_at,updated_at) "
        "VALUES(:id,1,:lab,'llm',0.9,0,'approved',:v,'2026-01-01','2026-01-01')"),
        {"id": 90000 + doc_id, "lab": label, "v": version_id})
    db.commit()


def test_graph_documents_lists_only_docs_with_instances(db):
    docs = graph_documents(db, max_clearance=3)
    assert isinstance(docs, list)
    assert all("documentId" in d and "instanceCount" in d for d in docs)
    assert all(d["instanceCount"] > 0 for d in docs)

    _make_doc_instance(db, 901, 901, "测试实例A")
    _make_doc_instance(db, 902, 902, "测试实例B")
    docs = graph_documents(db, max_clearance=3)
    by_id = {d["documentId"]: d for d in docs}
    assert 901 in by_id and 902 in by_id
    assert by_id[901]["documentTitle"] == "条令901"
    assert by_id[901]["instanceCount"] >= 1


def test_instance_nodes_carry_document_id(db):
    _make_doc_instance(db, 903, 903, "文档标识测试实例")
    data = graph_data(db, max_clearance=3, domain=None, view_code=None, layer=None,
                      keyword=None, max_nodes=1000, task_code=None, max_tasks=120)
    inst = [n for n in data["nodes"] if n["kind"] == "instance" and n.get("refId") == 90000 + 903]
    assert len(inst) == 1
    assert inst[0]["documentId"] == 903
    assert inst[0]["documentTitle"] == "条令903"


def test_graph_data_document_filter(db):
    _make_doc_instance(db, 904, 904, "文档过滤实例X")
    _make_doc_instance(db, 905, 905, "文档过滤实例Y")
    data = graph_data(db, max_clearance=3, domain=None, view_code=None, layer=None,
                      keyword=None, max_nodes=1000, task_code=None, max_tasks=120,
                      document_id=904)
    inst = [n for n in data["nodes"] if n["kind"] == "instance"]
    assert inst
    assert all(n.get("documentId") == 904 for n in inst)
    assert not any(n.get("refId") == 90000 + 905 for n in inst)

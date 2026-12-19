"""M14 回归：中文主名称、候选确认冻结、实例修订、视图/图谱裁剪。"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.errors import BadRequestError, ConflictError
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


def test_term_candidate_edit_confirm_freezes(db):
    from app.domain.services import capabilities_service as svc
    from app.infrastructure.repositories import capabilities_repo as repo

    s, _ = db
    tid = repo.create_term(s, canonical=" tactical mobility ", language="en",
                           definition=None, domain="Activities", classification=0,
                           alts=[], user_id=1, label_en="Tactical Mobility",
                           workflow_status="candidate", source="extracted")
    with pytest.raises(ConflictError):
        svc.to_ontology(s, tid, 1, "tester", 3)

    with pytest.raises(BadRequestError):
        svc.update_term(s, tid, canonical="Tactical Mobility", label_en=None,
                        definition=None, domain=None, user_id=1, user_name="tester",
                        max_clearance=3)

    updated = svc.update_term(s, tid, canonical="战术机动", label_en="Tactical Mobility",
                              definition=None, domain="Activities", user_id=1,
                              user_name="tester", max_clearance=3)
    assert updated["canonical"] == "战术机动"
    assert updated["label_en"] == "Tactical Mobility"

    result = svc.confirm_term(s, tid, 1, "tester", 3)
    assert result["frozen"] is True and result["ontologyNodeId"]
    node = s.execute(text("SELECT label_zh,label_en,frozen FROM ontology_node WHERE id=:n"),
                     {"n": result["ontologyNodeId"]}).mappings().first()
    assert node["label_zh"] == "战术机动"
    assert node["label_en"] == "Tactical Mobility"
    assert node["frozen"] == 1
    with pytest.raises(ConflictError):
        svc.update_term(s, tid, canonical="其他", label_en=None, definition=None,
                        domain=None, user_id=1, user_name="tester", max_clearance=3)


def test_instance_patch_requires_chinese_label(db):
    from app.domain.services import domain_ontology_service, instance_service
    from app.infrastructure.repositories import instance_repo

    s, _ = db
    domain_ontology_service.rebuild(s, user_id=1, user_name="tester")
    iid = instance_repo.promote(
        s, ontology_node_id=1, label="测试实例", label_en="Test Instance", layer="L1",
        source_channel="llm", confidence=0.8, version_id=None, result_id=None,
        classification=0, evidence_ids=[], node_links=[1], views=["AV-2"],
        domains=["Activities"], tasks=["1.1.1"])
    s.commit()
    with pytest.raises(BadRequestError):
        instance_service.patch_dimensions(
            s, iid, user_id=1, user_name="tester", max_clearance=3,
            node_links=None, views=None, domains=None, tasks=None,
            classification=None, label="English Only")
    detail = instance_service.patch_dimensions(
        s, iid, user_id=1, user_name="tester", max_clearance=3,
        node_links=None, views=None, domains=None, tasks=None,
        classification=None, label="中文实例", label_en="Chinese Instance")
    assert detail["label"] == "中文实例" and detail["labelEn"] == "Chinese Instance"


def test_view_facets_and_subgraph(db):
    from app.domain.services import domain_ontology_service, projection_service
    from app.infrastructure.repositories import capabilities_repo, instance_repo

    s, _ = db
    built = domain_ontology_service.rebuild(s, user_id=1, user_name="tester")
    assert built["tasks"] > 0
    iid = instance_repo.promote(
        s, ontology_node_id=1, label="测试", layer="L1", source_channel="llm",
        confidence=0.8, version_id=None, result_id=None, classification=0,
        evidence_ids=[], node_links=[1], views=["AV-2"], domains=["Activities"],
        tasks=["1.1.1"])
    s.commit()
    facets = projection_service.facets(s, 3)
    assert "Activities" in facets["domains"]
    sub = capabilities_repo.graph_subgraph(s, node_key="task:1.1.1", hops=2,
                                           relations=[], max_clearance=3)
    assert sub["root"] == "task:1.1.1"
    assert sub["stats"]["nodes"] >= 1
    filtered = capabilities_repo.graph_subgraph(s, node_key="task:1.1.1", hops=1,
                                                relations=["task_foundation"], max_clearance=3)
    assert all(e["type"] == "task_foundation" for e in filtered["edges"])

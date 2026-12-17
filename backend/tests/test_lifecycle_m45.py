"""M4/M5 单元测试：七态迁移、一致性检查、状态字面值。"""
import pytest

from app.domain import lifecycle
from app.domain.services import consistency


class TestLifecycleStates:
    def test_seven_states_exact(self):
        assert set(lifecycle.STATES) == {
            "candidate", "approved", "deprecated", "superseded",
            "conflicted", "retracted", "experimental",
        }
        assert len(lifecycle.STATES) == 7

    @pytest.mark.parametrize("old,event,expected", [
        ("candidate", "approved", "approved"),
        ("candidate", "rejected", "retracted"),
        ("candidate", "retract", "retracted"),
        ("approved", "supersede", "superseded"),
        ("approved", "conflict", "conflicted"),
        ("approved", "deprecate", "deprecated"),
        ("experimental", "verify", "approved"),
        ("conflicted", "resolve", "approved"),
    ])
    def test_legal_transitions(self, old, event, expected):
        r = lifecycle.transition(old, event)
        assert r.allowed is True
        assert r.target == expected

    @pytest.mark.parametrize("old", ["retracted", "deprecated", "superseded"])
    def test_terminal_cannot_direct_approved(self, old):
        r = lifecycle.transition(old, "approved")
        assert r.allowed is False
        assert "新版本" in r.reason

    def test_illegal_transition(self):
        r = lifecycle.transition("candidate", "supersede")
        assert r.allowed is False

    def test_unknown_state(self):
        r = lifecycle.transition("bogus", "approved")
        assert r.allowed is False

    def test_default_and_publishable(self):
        assert lifecycle.default_state() == "candidate"
        assert lifecycle.is_publishable("approved") is True
        assert lifecycle.is_publishable("candidate") is False


class TestConsistencyReport:
    def test_add_marks_failed(self):
        rep = consistency.ConsistencyReport()
        assert rep.passed is True
        rep.add("no_evidence", "1", "无证据")
        assert rep.passed is False
        assert rep.issues[0]["kind"] == "no_evidence"

    def test_check_instance_missing(self):
        from sqlalchemy import create_engine, text
        from sqlalchemy.orm import sessionmaker
        eng = create_engine("sqlite:///:memory:")
        with eng.begin() as conn:
            conn.execute(text(
                "CREATE TABLE instance(id INTEGER PRIMARY KEY, ontology_node_id INTEGER, "
                "label TEXT, classification INTEGER, review_status TEXT, lifecycle_state TEXT, "
                "layer TEXT, source_channel TEXT, confidence REAL, version_id INTEGER, "
                "result_id INTEGER, created_at TEXT, updated_at TEXT, deleted_at TEXT)"
            ))
        db = sessionmaker(bind=eng)()
        rep = consistency.check_instance(db, 999, 3)
        assert rep.passed is False
        assert any(i["kind"] == "missing_instance" for i in rep.issues)

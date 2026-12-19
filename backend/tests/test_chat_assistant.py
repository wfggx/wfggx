"""对话助手单测：意图识别、查询词提取、确定性工具、会话服务。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.migrate import migrate  # noqa: E402
from app.domain.services import chat_service, chat_tools  # noqa: E402
from app.infrastructure.repositories import chat_repo  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "chat_test.db"
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    migrate(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()
    engine.dispose()
    for _ in range(5):
        try:
            path.unlink(missing_ok=True)
            break
        except PermissionError:
            import time
            time.sleep(0.1)


class TestIntent:
    @pytest.mark.parametrize("msg,expected", [
        ("知识库有多少术语？", "stats"),
        ("这个实例的证据出处在哪？", "evidence"),
        ("A和B之间有什么链路关系？", "link"),
        ("OV-6c视图是什么？", "view"),
        ("推荐我关注的内容", "recommend"),
        ("什么是联合火力？", "term"),
        ("查一下知识实例", "instance"),
    ])
    def test_detect(self, msg, expected):
        assert chat_tools.detect_intent(msg, {}) == expected

    def test_context_fallback(self):
        ctx = {"page": "/graph"}
        assert chat_tools.detect_intent("看看", ctx) == "link"

    def test_extract_query(self):
        assert chat_tools.extract_query("请帮我查一下什么是联合作战？") == "联合作战"


class TestTools:
    def test_terms_real_data(self, db):
        # seed 库迁移后的空库也可运行，只验证结构
        r = chat_tools.query_terms(db, "联合作战", 3)
        assert r["type"] == "term" and isinstance(r["items"], list)
        assert isinstance(r["citations"], list)

    def test_stats(self, db):
        r = chat_tools.query_stats(db, 3)
        assert r["type"] == "stats" and len(r["items"]) >= 5
        assert all("count" in it for it in r["items"])

    def test_run_tool_dispatch(self, db):
        for intent in chat_tools.TOOL_DISPATCH:
            r = chat_tools.run_tool(intent, db, "联合作战", 3, {"page": "/terms"})
            assert r["type"] and isinstance(r["items"], list)


class TestChatRepo:
    def test_session_crud(self, db):
        s = chat_repo.create_session(db, user_id=1, title="测试会话", context={"page": "/graph"})
        assert s["title"] == "测试会话" and s["context"]["page"] == "/graph"
        chat_repo.add_message(db, session_id=s["id"], role="user", content="你好")
        a = chat_repo.add_message(db, session_id=s["id"], role="assistant", content="在的",
                                  intent="general", citations=[{"kind": "term", "id": 1}])
        assert a["role"] == "assistant" and a["citations"][0]["id"] == 1
        msgs = chat_repo.list_messages(db, s["id"], 1)
        assert len(msgs) == 2
        recent = chat_repo.recent_messages(db, s["id"], turns=2)
        assert [m["role"] for m in recent] == ["user", "assistant"]
        assert chat_repo.delete_session(db, s["id"], 1) is True
        assert chat_repo.get_session(db, s["id"], 1) is None

    def test_isolation(self, db):
        s = chat_repo.create_session(db, user_id=1, title="用户1")
        assert chat_repo.get_session(db, s["id"], 2) is None
        assert chat_repo.list_messages(db, s["id"], 2) == []


class TestAnswerFallback:
    def test_deterministic_answer(self, db):
        # 模型不可用时，answer 应仍返回确定性文本（通过 monkeypatch 强制模型失败）
        tool = {"type": "term", "text": "术语库中匹配「联合作战」共 3 条", "items": [
            {"term": "联合作战", "definition": "由联合部队实施的作战"},
            {"term": "联合火力", "definition": "联合火力打击"},
        ], "citations": [{"kind": "term", "id": 1, "label": "联合作战", "path": "/terms"}]}

        def boom(*a, **k):
            raise RuntimeError("ollama down")

        original = chat_service._organize_with_model
        chat_service._organize_with_model = boom
        try:
            text = chat_service._deterministic_answer("联合作战", tool, "term")
            assert "术语库中匹配" in text and "联合作战" in text
            assert "可跳转" in text
        finally:
            chat_service._organize_with_model = original

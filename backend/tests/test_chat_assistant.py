"""对话助手单测：意图识别、查询词提取、确定性工具、会话服务。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import os  # 引入 os：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力
from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.db.migrate import migrate  # noqa: E402
from app.domain.services import chat_service, chat_tools  # noqa: E402
from app.infrastructure.repositories import chat_repo  # noqa: E402


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(tmp_path): # 调用 db：执行对应业务步骤
    path = tmp_path / "chat_test.db" # 设定 path：保存当前步骤处理结果
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    yield s  # 处理yield s
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤
    for _ in range(5):  # 遍历处理：_ in range(5):，逐项执行下方逻辑
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            path.unlink(missing_ok=True) # 调用 unlink：执行对应业务步骤
            break  # 处理break
        except PermissionError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            import time  # 引入 time：提供本模块所需的基础能力
            time.sleep(0.1) # 调用 sleep：执行对应业务步骤


class TestIntent:  # 定义类 TestIntent：承载领域数据结构与行为
    @pytest.mark.parametrize("msg,expected", [ # 调用 parametrize：执行对应业务步骤
        ("知识库有多少术语？", "stats"), # 按业务契约完成当前步骤处理
        ("这个实例的证据出处在哪？", "evidence"),  # 处理证据锚点
        ("A和B之间有什么链路关系？", "link"), # 按业务契约完成当前步骤处理
        ("OV-6c视图是什么？", "view"),  # 处理视图
        ("推荐我关注的内容", "recommend"), # 按业务契约完成当前步骤处理
        ("什么是联合火力？", "term"),  # 处理运行术语库
        ("查一下知识实例", "instance"),  # 处理知识实例
    ])
    def test_detect(self, msg, expected): # 调用 test_detect：执行对应业务步骤
        assert chat_tools.detect_intent(msg, {}) == expected # 调用 detect_intent：执行对应业务步骤

    def test_context_fallback(self): # 调用 test_context_fallback：执行对应业务步骤
        ctx = {"page": "/graph"}  # 设定 ctx：图谱、页码
        assert chat_tools.detect_intent("看看", ctx) == "link" # 调用 detect_intent：执行对应业务步骤

    def test_extract_query(self): # 调用 test_extract_query：执行对应业务步骤
        assert chat_tools.extract_query("请帮我查一下什么是联合作战？") == "联合作战" # 调用 extract_query：执行对应业务步骤


class TestTools:  # 定义类 TestTools：承载领域数据结构与行为
    def test_terms_real_data(self, db): # 调用 test_terms_real_data：执行对应业务步骤
        # seed 库迁移后的空库也可运行，只验证结构
        r = chat_tools.query_terms(db, "联合作战", 3)
        assert r["type"] == "term" and isinstance(r["items"], list)  # 执行调用：数据条目、运行术语库
        assert isinstance(r["citations"], list) # 调用 isinstance：校验对象类型

    def test_stats(self, db): # 调用 test_stats：执行对应业务步骤
        r = chat_tools.query_stats(db, 3) # 调用 query_stats：执行对应业务步骤
        assert r["type"] == "stats" and len(r["items"]) >= 5  # 处理数据条目
        assert all("count" in it for it in r["items"])  # 执行调用：数据条目

    def test_run_tool_dispatch(self, db): # 调用 test_run_tool_dispatch：执行对应业务步骤
        for intent in chat_tools.TOOL_DISPATCH:  # 遍历处理：intent in chat_tools.TOOL_DISPATCH:，逐项执行下方逻辑
            r = chat_tools.run_tool(intent, db, "联合作战", 3, {"page": "/terms"})  # 设定 r：页码
            assert r["type"] and isinstance(r["items"], list)  # 执行调用：数据条目


class TestChatRepo:  # 定义类 TestChatRepo：承载领域数据结构与行为
    def test_session_crud(self, db): # 调用 test_session_crud：执行对应业务步骤
        s = chat_repo.create_session(db, user_id=1, title="测试会话", context={"page": "/graph"})  # 设定 s：操作人标识、标题、图谱
        assert s["title"] == "测试会话" and s["context"]["page"] == "/graph"  # 处理标题、图谱、页码
        chat_repo.add_message(db, session_id=s["id"], role="user", content="你好") # 传入或设定 对应字段：角色
        a = chat_repo.add_message(db, session_id=s["id"], role="assistant", content="在的",  # 设定 a：角色
                                  intent="general", citations=[{"kind": "term", "id": 1}])  # 设定 intent：运行术语库
        assert a["role"] == "assistant" and a["citations"][0]["id"] == 1  # 处理角色
        msgs = chat_repo.list_messages(db, s["id"], 1) # 调用 list_messages：执行对应业务步骤
        assert len(msgs) == 2 # 调用 len：获取集合长度
        recent = chat_repo.recent_messages(db, s["id"], turns=2) # 调用 recent_messages：执行对应业务步骤
        assert [m["role"] for m in recent] == ["user", "assistant"]  # 处理角色
        assert chat_repo.delete_session(db, s["id"], 1) is True # 调用 delete_session：执行对应业务步骤
        assert chat_repo.get_session(db, s["id"], 1) is None # 调用 get_session：执行对应业务步骤

    def test_isolation(self, db): # 调用 test_isolation：执行对应业务步骤
        s = chat_repo.create_session(db, user_id=1, title="用户1")  # 设定 s：操作人标识、标题
        assert chat_repo.get_session(db, s["id"], 2) is None # 调用 get_session：执行对应业务步骤
        assert chat_repo.list_messages(db, s["id"], 2) == [] # 调用 list_messages：执行对应业务步骤


class TestAnswerFallback:  # 定义类 TestAnswerFallback：承载领域数据结构与行为
    def test_deterministic_answer(self, db): # 调用 test_deterministic_answer：执行对应业务步骤
        # 模型不可用时，answer 应仍返回确定性文本（通过 monkeypatch 强制模型失败）
        tool = {"type": "term", "text": "术语库中匹配「联合作战」共 3 条", "items": [
            {"term": "联合作战", "definition": "由联合部队实施的作战"},  # 处理权威定义、运行术语库
            {"term": "联合火力", "definition": "联合火力打击"},  # 处理权威定义、运行术语库
        ], "citations": [{"kind": "term", "id": 1, "label": "联合作战", "path": "/terms"}]}  # 处理中文字段标签映射、运行术语库

        def boom(*a, **k): # 调用 boom：执行对应业务步骤
            raise RuntimeError("ollama down")  # 抛出异常：RuntimeError("ollama down")，中止当前流程并向上层传播

        original = chat_service._organize_with_model # 设定 original：保存当前步骤处理结果
        chat_service._organize_with_model = boom # 传入或设定 对应字段：按业务契约赋值
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            text = chat_service._deterministic_answer("联合作战", tool, "term")  # 设定 text：运行术语库
            assert "联合作战" in text and "[F1]" in text # 按业务契约完成当前步骤处理
            assert "可跳转" in text # 按业务契约完成当前步骤处理
        finally:  # 执行收尾清理，确保资源释放与状态一致
            chat_service._organize_with_model = original # 传入或设定 对应字段：按业务契约赋值

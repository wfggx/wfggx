"""M4/M5 单元测试：七态迁移、一致性检查、状态字面值。"""
import pytest  # 引入 pytest：提供本模块所需的基础能力

from app.domain import lifecycle  # 引入 app.domain：提供本模块所需的基础能力
from app.domain.services import consistency  # 引入 app.domain.services：提供本模块所需的基础能力


class TestLifecycleStates:  # 定义类 TestLifecycleStates：承载领域数据结构与行为
    def test_seven_states_exact(self): # 调用 test_seven_states_exact：执行对应业务步骤
        assert set(lifecycle.STATES) == { # 调用 set：设定字段值
            "candidate", "approved", "deprecated", "superseded", # 按业务契约完成当前步骤处理
            "conflicted", "retracted", "experimental", # 按业务契约完成当前步骤处理
        }
        assert len(lifecycle.STATES) == 7 # 调用 len：获取集合长度

    @pytest.mark.parametrize("old,event,expected", [ # 调用 parametrize：执行对应业务步骤
        ("candidate", "approved", "approved"), # 按业务契约完成当前步骤处理
        ("candidate", "rejected", "retracted"), # 按业务契约完成当前步骤处理
        ("candidate", "retract", "retracted"), # 按业务契约完成当前步骤处理
        ("approved", "supersede", "superseded"), # 按业务契约完成当前步骤处理
        ("approved", "conflict", "conflicted"),  # 处理冲突检测
        ("approved", "deprecate", "deprecated"), # 按业务契约完成当前步骤处理
        ("experimental", "verify", "approved"), # 按业务契约完成当前步骤处理
        ("conflicted", "resolve", "approved"), # 按业务契约完成当前步骤处理
    ])
    def test_legal_transitions(self, old, event, expected): # 调用 test_legal_transitions：执行对应业务步骤
        r = lifecycle.transition(old, event) # 调用 transition：执行对应业务步骤
        assert r.allowed is True # 按业务契约完成当前步骤处理
        assert r.target == expected # 按业务契约完成当前步骤处理

    @pytest.mark.parametrize("old", ["retracted", "deprecated", "superseded"]) # 调用 parametrize：执行对应业务步骤
    def test_terminal_cannot_direct_approved(self, old): # 调用 test_terminal_cannot_direct_approved：执行对应业务步骤
        r = lifecycle.transition(old, "approved") # 调用 transition：执行对应业务步骤
        assert r.allowed is False # 按业务契约完成当前步骤处理
        assert "新版本" in r.reason # 按业务契约完成当前步骤处理

    def test_illegal_transition(self): # 调用 test_illegal_transition：执行对应业务步骤
        r = lifecycle.transition("candidate", "supersede") # 调用 transition：执行对应业务步骤
        assert r.allowed is False # 按业务契约完成当前步骤处理

    def test_unknown_state(self): # 调用 test_unknown_state：执行对应业务步骤
        r = lifecycle.transition("bogus", "approved") # 调用 transition：执行对应业务步骤
        assert r.allowed is False # 按业务契约完成当前步骤处理

    def test_default_and_publishable(self): # 调用 test_default_and_publishable：执行对应业务步骤
        assert lifecycle.default_state() == "candidate" # 调用 default_state：执行对应业务步骤
        assert lifecycle.is_publishable("approved") is True # 调用 is_publishable：执行对应业务步骤
        assert lifecycle.is_publishable("candidate") is False # 调用 is_publishable：执行对应业务步骤


class TestConsistencyReport:  # 定义类 TestConsistencyReport：承载领域数据结构与行为
    def test_add_marks_failed(self): # 调用 test_add_marks_failed：执行对应业务步骤
        rep = consistency.ConsistencyReport() # 调用 ConsistencyReport：执行对应业务步骤
        assert rep.passed is True # 按业务契约完成当前步骤处理
        rep.add("no_evidence", "1", "无证据") # 调用 add：执行对应业务步骤
        assert rep.passed is False # 按业务契约完成当前步骤处理
        assert rep.issues[0]["kind"] == "no_evidence" # 按业务契约完成当前步骤处理

    def test_check_instance_missing(self): # 调用 test_check_instance_missing：执行对应业务步骤
        from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
        from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力
        eng = create_engine("sqlite:///:memory:") # 调用 create_engine：执行对应业务步骤
        with eng.begin() as conn:  # 上下文管理：自动获取并释放资源
            conn.execute(text( # 调用 text：执行对应业务步骤
                "CREATE TABLE instance(id INTEGER PRIMARY KEY, ontology_node_id INTEGER, "  # 处理本体节点锚点、知识实例
                "label TEXT, classification INTEGER, review_status TEXT, lifecycle_state TEXT, "  # 处理密级、复核状态、中文字段标签映射
                "layer TEXT, source_channel TEXT, confidence REAL, version_id INTEGER, "  # 处理抽取通道、版本归属、置信度、本体层级
                "result_id INTEGER, created_at TEXT, updated_at TEXT, deleted_at TEXT)"  # 处理软删除时间、创建时间、更新时间
            ))
        db = sessionmaker(bind=eng)() # 调用 sessionmaker：执行对应业务步骤
        rep = consistency.check_instance(db, 999, 3) # 调用 check_instance：执行对应业务步骤
        assert rep.passed is False # 按业务契约完成当前步骤处理
        assert any(i["kind"] == "missing_instance" for i in rep.issues) # 调用 any：执行对应业务步骤

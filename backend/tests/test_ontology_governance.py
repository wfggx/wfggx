"""本体治理单测：重复主名合并、领域推断、幂等性。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import os  # 引入 os：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import tempfile  # 引入 tempfile：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.db.migrate import migrate  # 引入 app.db.migrate：提供本模块所需的基础能力
from app.db.seed import seed_all  # 引入 app.db.seed：提供本模块所需的基础能力
from app.domain.services import ontology_governance_service as gov  # 引入 app.domain.services：提供本模块所需的基础能力


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(): # 调用 db：执行对应业务步骤
    fd, path = tempfile.mkstemp(suffix=".db") # 调用 mkstemp：执行对应业务步骤
    os.close(fd) # 调用 close：执行对应业务步骤
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    seed_all(engine) # 调用 seed_all：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    yield s  # 处理yield s
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        os.unlink(path) # 调用 unlink：执行对应业务步骤
    except OSError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        pass  # Windows 文件锁，临时文件无害


class TestInferDomain:  # 定义类 TestInferDomain：承载领域数据结构与行为
    @pytest.mark.parametrize("label,expected", [ # 处理中文字段标签映射
        ("交战规则", "Rule"), # 按业务契约完成当前步骤处理
        ("联合火力打击", "ResourceFlow"), # 按业务契约完成当前步骤处理
        ("联合部队指挥官", "Performer"), # 按业务契约完成当前步骤处理
        ("联合作战区域", "Location"), # 按业务契约完成当前步骤处理
        ("效果度量", "Goals"), # 按业务契约完成当前步骤处理
    ])
    def test_signal_words(self, label, expected):  # 定义 test_signal_words：中文字段标签映射
        assert gov.infer_domain(label) == expected  # 处理中文字段标签映射

    def test_no_signal_returns_none(self): # 调用 test_no_signal_returns_none：执行对应业务步骤
        assert gov.infer_domain("某某") is None # 调用 infer_domain：执行对应业务步骤


class TestMergeDuplicates:  # 定义类 TestMergeDuplicates：承载领域数据结构与行为
    def test_merges_and_is_idempotent(self, db): # 调用 test_merges_and_is_idempotent：执行对应业务步骤
        # 造两条重复主名
        db.execute(text("INSERT INTO term(canonical,language,source,workflow_status,created_at,updated_at) "
                        "VALUES('测试重复术语','zh','extracted','confirmed',datetime('now'),datetime('now'))")) # 调用 datetime：执行对应业务步骤
        db.execute(text("INSERT INTO term(canonical,language,source,workflow_status,created_at,updated_at) "  # 写入数据库：创建时间、更新时间、运行术语库
                        "VALUES('测试重复术语','zh','extracted','confirmed',datetime('now'),datetime('now'))")) # 调用 datetime：执行对应业务步骤
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
        r1 = gov.merge_duplicate_terms(db, user_id=1, user_name="t")  # 设定 r1：操作人名称、操作人标识
        assert r1["terms_merged"] >= 1 # 按业务契约完成当前步骤处理
        r2 = gov.merge_duplicate_terms(db, user_id=1, user_name="t")  # 设定 r2：操作人名称、操作人标识
        # 第二次不应再合并重复的"测试重复术语"（已软删）
        assert r2["terms_merged"] == 0


class TestGovernFull:  # 定义类 TestGovernFull：承载领域数据结构与行为
    def test_govern_is_idempotent(self, db): # 调用 test_govern_is_idempotent：执行对应业务步骤
        r1 = gov.govern(db, user_id=1, user_name="t")  # 设定 r1：操作人名称、操作人标识
        # 再跑一次：不应新增链接/边/合并
        edges_before = db.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()
        links_before = db.execute(text("SELECT COUNT(*) FROM term_ontology_link")).scalar_one()  # 设定 links_before：术语与本体节点关联表
        r2 = gov.govern(db, user_id=1, user_name="t")  # 设定 r2：操作人名称、操作人标识
        edges_after = db.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()  # 设定 edges_after：本体边表
        links_after = db.execute(text("SELECT COUNT(*) FROM term_ontology_link")).scalar_one()  # 设定 links_after：术语与本体节点关联表
        assert edges_after == edges_before # 按业务契约完成当前步骤处理
        assert links_after == links_before # 按业务契约完成当前步骤处理
        assert r2["merge"]["terms_merged"] == 0 # 按业务契约完成当前步骤处理

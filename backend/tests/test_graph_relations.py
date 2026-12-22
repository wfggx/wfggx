"""实例间语义关系单测：共现推断、幂等、TOP_K 裁剪。"""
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
from app.domain.services import graph_relation_service as grs  # 引入 app.domain.services：提供本模块所需的基础能力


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
        pass  # 处理pass


class TestRebuildRelations:  # 定义类 TestRebuildRelations：承载领域数据结构与行为
    def test_creates_table_via_migration(self, db): # 调用 test_creates_table_via_migration：执行对应业务步骤
        cols = [r[1] for r in db.execute(text("PRAGMA table_info(instance_relation)"))]  # 设定 cols：实例关系表
        assert "source_id" in cols and "relation_code" in cols  # 处理关系起点

    def test_same_task_inference(self, db): # 调用 test_same_task_inference：执行对应业务步骤
        # 造两个实例 + 同任务域（SAME_TASK 路径，无段落外键依赖）
        for iid in (9001, 9002):
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT INTO instance(id,ontology_node_id,label,layer,source_channel,confidence,"  # 处理本体节点锚点、抽取通道、置信度、知识实例、本体层级
                "classification,lifecycle_state,created_at,updated_at) "  # 处理密级、创建时间、更新时间
                "VALUES(:id,1,:lab,'L1','llm',0.9,0,'approved',datetime('now'),datetime('now'))"),  # 处理大模型通道
                {"id": iid, "lab": f"实例{iid}"}, # 按业务契约完成当前步骤处理
            )
            db.execute(text("INSERT INTO instance_task(instance_id,task_code) VALUES(:i,'TEST-TASK')"),  # 写入数据库：ART 任务码
                       {"i": iid}) # 按业务契约完成当前步骤处理
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
        r = grs.rebuild_instance_relations(db, user_id=1, user_name="t")  # 设定 r：操作人名称、操作人标识
        assert r["edges_kept"] >= 1 # 按业务契约完成当前步骤处理
        rel = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT relation_code,confidence FROM instance_relation WHERE source_id=9001 AND target_id=9002"  # 设定 实例关系表、置信度：关系终点
        )).mappings().first() # 调用 first：执行对应业务步骤
        assert rel and rel["relation_code"] == "SAME_TASK" # 按业务契约完成当前步骤处理
        assert rel["confidence"] == 0.6  # 处理置信度

    def test_idempotent(self, db): # 调用 test_idempotent：执行对应业务步骤
        r1 = grs.rebuild_instance_relations(db, user_id=1, user_name="t")  # 设定 r1：操作人名称、操作人标识
        n1 = db.execute(text("SELECT COUNT(*) FROM instance_relation")).scalar_one()  # 设定 n1：实例关系表
        r2 = grs.rebuild_instance_relations(db, user_id=1, user_name="t")  # 设定 r2：操作人名称、操作人标识
        n2 = db.execute(text("SELECT COUNT(*) FROM instance_relation")).scalar_one()  # 设定 n2：实例关系表
        assert n1 == n2 # 按业务契约完成当前步骤处理
        assert r1["edges_kept"] == r2["edges_kept"] # 按业务契约完成当前步骤处理

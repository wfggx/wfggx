"""视图编辑 → 实例数据本体同步服务 + 节点绑定映射单测。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力
from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.db.migrate import migrate  # noqa: E402
from app.domain.services import view_data_sync as sync  # noqa: E402
from app.infrastructure.repositories import view_binding_repo as bindings  # noqa: E402


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(tmp_path): # 调用 db：执行对应业务步骤
    path = tmp_path / "data_sync_test.db" # 设定 path：保存当前步骤处理结果
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,label_en,layer,created_at) "  # 处理本体节点表、创建时间、中文标签、英文标签、本体层级
                   "VALUES(1,'T-1','kg:T-1','原本体','Old Onto','L1','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,label_en,source_channel,created_at,updated_at) "  # 处理本体节点锚点、抽取通道、创建时间、更新时间、知识实例
                   "VALUES(1,1,'原实例','Old Inst','llm','2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "  # 处理本体节点锚点、抽取通道、创建时间、更新时间、知识实例
                   "VALUES(2,1,'第二实例','llm','2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    s.execute(text("INSERT INTO term(id,source,canonical,label_en,created_at,updated_at) "  # 处理创建时间、更新时间、英文标签、运行术语库
                   "VALUES(1,'seed','原术语','Old Term','2026-01-01','2026-01-01')"))  # 执行调用：初始化数据
    s.commit() # 调用 commit：提交事务落库
    yield s  # 处理yield s
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤


def test_intrinsic_parse(): # 调用 test_intrinsic_parse：执行对应业务步骤
    assert bindings.parse_intrinsic("i1") == ("instance", 1)  # 执行调用：知识实例
    assert bindings.parse_intrinsic("i:2") == ("instance", 2)  # 执行调用：知识实例
    assert bindings.parse_intrinsic("o:3") == ("ontology", 3) # 调用 parse_intrinsic：执行对应业务步骤
    assert bindings.parse_intrinsic("t:4") == ("term", 4)  # 执行调用：运行术语库
    assert bindings.parse_intrinsic("row:情报") is None # 调用 parse_intrinsic：执行对应业务步骤


def test_bind_and_resolve(db): # 调用 test_bind_and_resolve：执行对应业务步骤
    assert bindings.object_exists(db, "instance", 1)  # 执行调用：知识实例
    assert not bindings.object_exists(db, "instance", 999)  # 执行调用：知识实例
    bindings.bind(db, "CV-5", "row:情报", "instance", 1, "原实例", 1)  # 执行调用：知识实例
    r = bindings.resolve(db, "CV-5", "row:情报") # 调用 resolve：执行对应业务步骤
    assert r["objectType"] == "instance" and r["objectId"] == 1  # 处理知识实例
    assert r["source"] == "binding" # 按业务契约完成当前步骤处理
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    assert len(bindings.load(db, "CV-5")) == 1 # 调用 load：执行对应业务步骤
    assert bindings.unbind(db, "CV-5", "row:情报") # 调用 unbind：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    assert bindings.resolve(db, "CV-5", "row:情报") is None # 调用 resolve：执行对应业务步骤


def test_intrinsic_node_rename_writes_instance(db): # 调用 test_intrinsic_node_rename_writes_instance：执行对应业务步骤
    nodes = [{"nodeId": "i1", "label": "新实例名", "x": 1, "y": 1}]  # 设定 nodes：中文字段标签映射
    rep = sync.sync_edits(db, "OV-5b", nodes, [], 1) # 调用 sync_edits：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    assert any(w["nodeId"] == "i1" and w["objectType"] == "instance" for w in rep.nodes_written)  # 执行调用：知识实例
    label = db.execute(text("SELECT label FROM instance WHERE id=1")).scalar()  # 设定 中文字段标签映射：知识实例、中文字段标签映射
    assert label == "新实例名"  # 处理中文字段标签映射


def test_bound_header_rename_writes_instance_and_en(db): # 调用 test_bound_header_rename_writes_instance_and_en：执行对应业务步骤
    bindings.bind(db, "CV-5", "row:情报", "instance", 1, "原实例", 1)  # 执行调用：知识实例
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    nodes = [{"nodeId": "row:情报", "label": "情报(改)", "labelEn": "INTEL", "x": 0, "y": 0}]  # 设定 nodes：英文标签、中文字段标签映射
    rep = sync.sync_edits(db, "CV-5", nodes, [], 1) # 调用 sync_edits：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    assert any(w["nodeId"] == "row:情报" for w in rep.nodes_written) # 调用 any：执行对应业务步骤
    row = db.execute(text("SELECT label,label_en FROM instance WHERE id=1")).first()  # 设定 row：知识实例、英文标签、中文字段标签映射
    assert row[0] == "情报(改)" and row[1] == "INTEL" # 按业务契约完成当前步骤处理


def test_unbound_node_skipped(db): # 调用 test_unbound_node_skipped：执行对应业务步骤
    nodes = [{"nodeId": "manual:x", "label": "手工", "x": 0, "y": 0}]  # 设定 nodes：中文字段标签映射
    rep = sync.sync_edits(db, "OV-5b", nodes, [], 1) # 调用 sync_edits：执行对应业务步骤
    assert "manual:x" in rep.skipped_unbound # 按业务契约完成当前步骤处理
    assert not rep.nodes_written # 按业务契约完成当前步骤处理


def test_ontology_and_term_rename(db): # 调用 test_ontology_and_term_rename：执行对应业务步骤
    nodes = [ # 设定 nodes：保存当前步骤处理结果
        {"nodeId": "o:1", "label": "新本体", "x": 0, "y": 0},  # 处理中文字段标签映射
        {"nodeId": "t:1", "label": "新术语", "x": 0, "y": 0},  # 处理中文字段标签映射
    ]
    sync.sync_edits(db, "__semantic__", nodes, [], 1) # 调用 sync_edits：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    assert db.execute(text("SELECT label_zh FROM ontology_node WHERE id=1")).scalar() == "新本体"  # 处理本体节点表、中文标签
    assert db.execute(text("SELECT canonical FROM term WHERE id=1")).scalar() == "新术语"  # 处理运行术语库


def test_relation_writeback(db): # 调用 test_relation_writeback：执行对应业务步骤
    bindings.bind(db, "__semantic__", "i:1", "instance", 1, None, 1)  # 执行调用：知识实例
    bindings.bind(db, "__semantic__", "i:2", "instance", 2, None, 1)  # 执行调用：知识实例
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    edges = [{"source": "i:1", "target": "i:2", "relation": "manual", "deleted": False}]  # 设定 edges：关系
    rep = sync.sync_edits(db, "__semantic__", [], edges, 1) # 调用 sync_edits：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    assert len(rep.edges_written) == 1 # 调用 len：获取集合长度
    row = db.execute(text("SELECT source_id,target_id,deleted FROM instance_relation_edit")).first()  # 设定 row：关系起点、关系终点
    assert row[0] == 1 and row[1] == 2 and row[2] == 0 # 按业务契约完成当前步骤处理


def test_relation_delete_writeback(db): # 调用 test_relation_delete_writeback：执行对应业务步骤
    bindings.bind(db, "__semantic__", "i:1", "instance", 1, None, 1)  # 执行调用：知识实例
    bindings.bind(db, "__semantic__", "i:2", "instance", 2, None, 1)  # 执行调用：知识实例
    db.execute(text("INSERT INTO instance_relation_edit(view_code,source_id,target_id,relation_code,deleted,created_at) "  # 写入数据库：创建时间、DoDAF 视图码、关系起点、关系终点
                    "VALUES('__semantic__',1,2,'manual',0,'2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    edges = [{"source": "i:1", "target": "i:2", "relation": "manual", "deleted": True}]  # 设定 edges：关系
    sync.sync_edits(db, "__semantic__", [], edges, 1) # 调用 sync_edits：执行对应业务步骤
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    deleted = db.execute(text("SELECT deleted FROM instance_relation_edit WHERE source_id=1 AND target_id=2")).scalar()  # 设定 deleted：关系起点、关系终点
    assert deleted == 1 # 按业务契约完成当前步骤处理

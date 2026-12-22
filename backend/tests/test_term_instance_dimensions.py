"""回归：术语实例保存时从 term_id 反查真实领域/本体节点/视图补齐归属。

缺陷背景：_assign_term_views_domains 原读 payload['domain']，而术语抽取 payload
只含 term_id，导致领域与本体节点挂接永远缺失。修复后从 term.domain 与
term_ontology_link 反查真实语义关联。
"""
import os  # 引入 os：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import tempfile  # 引入 tempfile：提供本模块所需的基础能力
import json  # 引入 json：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.db.migrate import migrate  # 引入 app.db.migrate：提供本模块所需的基础能力
from app.db.seed import seed_all  # 引入 app.db.seed：提供本模块所需的基础能力


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(): # 调用 db：执行对应业务步骤
    fd, path = tempfile.mkstemp(suffix=".db") # 调用 mkstemp：执行对应业务步骤
    os.close(fd) # 调用 close：执行对应业务步骤
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    seed_all(engine) # 调用 seed_all：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    yield s, engine # 按业务契约完成当前步骤处理
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤
    Path(path).unlink(missing_ok=True) # 调用 unlink：执行对应业务步骤


def test_assign_term_dimensions_from_term_id(db): # 调用 test_assign_term_dimensions_from_term_id：执行对应业务步骤
    from app.domain.services import capabilities_service as svc  # 引入 app.domain.services：能力服务

    s, _ = db # 传入 s, _ 参数
    # 造一个带领域与本体映射的术语
    tid = s.execute(text(
        "INSERT INTO term(source,canonical,language,domain,classification,workflow_status,created_at,updated_at) "  # 处理密级、创建时间、更新时间、领域来源、运行术语库
        "VALUES('seed','测试术语','zh','Rule',0,'confirmed',datetime('now'),datetime('now'))"  # 处理初始化数据
    )).lastrowid # 按业务契约完成当前步骤处理
    nid = s.execute(text("SELECT id FROM ontology_node WHERE layer='L0' LIMIT 1")).scalar_one()  # 设定 nid：本体节点表、本体层级
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO term_ontology_link(term_id,ontology_node_id,link_type,created_by,created_at) "  # 处理术语与本体节点关联表、本体节点锚点、创建时间
        "VALUES(:t,:n,'realizes',1,datetime('now'))"), {"t": tid, "n": nid}) # 调用 datetime：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库

    # 造实例
    iid = s.execute(text(
        "INSERT INTO instance(ontology_node_id,label,layer,source_channel,confidence,review_status,"  # 处理本体节点锚点、抽取通道、复核状态、置信度、知识实例
        "classification,lifecycle_state,created_at,updated_at) "  # 处理密级、创建时间、更新时间
        "VALUES(:n,'测试术语','L1','llm',0.9,'approved',0,'approved',datetime('now'),datetime('now'))"),  # 处理大模型通道
        {"n": nid}).lastrowid # 按业务契约完成当前步骤处理
    s.commit() # 调用 commit：提交事务落库

    # 术语抽取 payload 只有 term_id（无 domain）—— 这是触发缺陷的关键
    result = {"payload_json": json.dumps({"label": "测试术语", "term_id": tid})}
    svc._assign_term_views_domains(s, iid, result)  # 执行调用：结果
    s.commit() # 调用 commit：提交事务落库

    dom = [r[0] for r in s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT domain_group FROM instance_domain WHERE instance_id=:i"), {"i": iid})] # 传入或设定 对应字段：按业务契约赋值
    nodes = [r[0] for r in s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": iid})]  # 设定 本体节点锚点：本体节点锚点
    views = [r[0] for r in s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT view_code FROM instance_view WHERE instance_id=:i"), {"i": iid})]  # 设定 DoDAF 视图码：DoDAF 视图码

    assert "Rule" in dom # 按业务契约完成当前步骤处理
    assert nid in nodes # 按业务契约完成当前步骤处理
    assert "AV-2" in views # 按业务契约完成当前步骤处理

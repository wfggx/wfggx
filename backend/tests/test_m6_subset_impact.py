"""M6 单测：裁剪六步/12 项 manifest/密级二次裁剪 + 影响分析闭包遍历。"""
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


@pytest.fixture()  # 声明装饰器 @pytest.fixture：附加路由、校验或缓存等横切能力
def db(): # 调用 db：执行对应业务步骤
    fd, path = tempfile.mkstemp(suffix=".db") # 调用 mkstemp：执行对应业务步骤
    os.close(fd) # 调用 close：执行对应业务步骤
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(engine) # 调用 migrate：执行对应业务步骤
    seed_all(engine) # 调用 seed_all：执行对应业务步骤
    Session = sessionmaker(bind=engine) # 调用 sessionmaker：执行对应业务步骤
    s = Session() # 调用 Session：执行对应业务步骤
    yield s, engine # 按业务契约完成当前步骤处理
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤
    Path(path).unlink(missing_ok=True) # 调用 unlink：执行对应业务步骤


def _seed_one_instance(s): # 调用 _seed_one_instance：执行对应业务步骤
    """手动造一个带证据/归属/生命周期的实例。"""
    now = "2026-01-01T00:00:00+00:00" # 设定 now：保存当前步骤处理结果
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,created_at,updated_at) "  # 处理最高密级权限、创建时间、更新时间、角色
        "VALUES('u','U','x','analyst',3,1,:n,:n)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    did = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "  # 处理密级、软删除时间、创建时间、更新时间、浏览器文档对象
        "VALUES('d','hash-test-m6','txt',1,:n,:n,NULL)"), {"n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    vid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document_version(document_id,version_no,version_type,created_at) "  # 处理文档版本表、文档归属、创建时间
        "VALUES(:d,1,'original',:n)"), {"d": did, "n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    pid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,char_end,created_at,updated_at) "  # 处理文档归属、版本归属、字符起始偏移、创建时间、更新时间
        "VALUES(:d,:v,0,1,'测试段落',0,4,:n,:n)"), {"d": did, "v": vid, "n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    iid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO instance(ontology_node_id,label,layer,source_channel,review_status,classification,"  # 处理本体节点锚点、密级、抽取通道、复核状态、知识实例
        "lifecycle_state,version_id,created_at,updated_at) "  # 处理版本归属、创建时间、更新时间
        "VALUES(1,'指挥官协调','L1','llm','approved',1,'approved',:v,:n,:n)"),  # 处理大模型通道
        {"v": vid, "n": now}).lastrowid # 按业务契约完成当前步骤处理
    s.execute(text("INSERT INTO instance_view(instance_id,view_code) VALUES(:i,'AV-1')"), {"i": iid})  # 执行调用：DoDAF 视图码
    s.execute(text("INSERT INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,1)"), {"i": iid})  # 执行调用：本体节点锚点
    eid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO evidence(paragraph_id,quote,page_no,char_start,char_end,created_at) "  # 处理字符起始偏移、创建时间、证据锚点、字符结束偏移
        "VALUES(:p,'测试',1,0,2,:n)"), {"p": pid, "n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"), {"i": iid, "e": eid}) # 调用 VALUES：执行对应业务步骤
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO knowledge_lifecycle(target_type,target_id,knowledge_status,created_at,updated_at) "  # 处理创建时间、更新时间、关系终点
        "VALUES('instance',:i,'approved',:n,:n)"), {"i": iid, "n": now})  # 执行调用：知识实例
    s.commit() # 调用 commit：提交事务落库
    return iid # 返回当前计算或渲染结果


def test_preview_and_manifest_12(db): # 调用 test_preview_and_manifest_12：执行对应业务步骤
    from app.domain.services import subset_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_one_instance(s) # 按业务契约完成当前步骤处理
    prev = subset_service.preview(s, {"viewCodes": ["AV-1"], "maxClearance": 3}) # 调用 preview：执行对应业务步骤
    assert prev["instanceCount"] >= 1 # 按业务契约完成当前步骤处理
    assert prev["viewCount"] >= 1 # 按业务契约完成当前步骤处理
    assert prev["evidenceCount"] >= 1 # 按业务契约完成当前步骤处理

    row = subset_service.create(s, name="测试裁剪", owner_id=1, user_name="u",  # 设定 row：操作人名称、名称
                                filters={"viewCodes": ["AV-1"], "maxClearance": 3}, publish=False) # 设定 filters：保存当前步骤处理结果
    assert row["completeness"] == 12 # 按业务契约完成当前步骤处理
    assert row["status"] == "draft"  # 处理状态、草稿
    s.commit() # 调用 commit：提交事务落库


def test_publish_gate_blocks_when_incomplete(db): # 调用 test_publish_gate_blocks_when_incomplete：执行对应业务步骤
    from app.core.errors import ContractViolationError  # 引入 app.core.errors：提供本模块所需的基础能力
    from app.infrastructure.repositories import subset_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    now = "2026-01-01T00:00:00+00:00" # 设定 now：保存当前步骤处理结果
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,created_at,updated_at) "  # 处理最高密级权限、创建时间、更新时间、角色
        "VALUES('u2','U','x','engineer',3,1,:n,:n)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库
    manifest = {"ontology": {}, "instances": []}  # 缺 10 项
    with pytest.raises(ContractViolationError):  # 上下文管理：自动获取并释放资源
        subset_repo.create(s, name="残缺", owner_id=1, filters={},  # 设定 名称：名称
                           manifest=manifest, classification=0, publish=True)  # 设定 manifest：密级
    s.rollback() # 调用 rollback：回滚事务


def test_export_secondary_clearance_filter(db): # 调用 test_export_secondary_clearance_filter：执行对应业务步骤
    from app.domain.services import subset_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_one_instance(s) # 按业务契约完成当前步骤处理
    row = subset_service.create(s, name="低密级包", owner_id=1, user_name="u",  # 设定 row：操作人名称、名称
                                filters={"maxClearance": 1}, publish=True) # 设定 filters：保存当前步骤处理结果
    s.commit() # 调用 commit：提交事务落库
    manifest = subset_service.export(s, row["id"], recipient_clearance=1,  # 设定 manifest：导出
                                     user_id=1, user_name="u", creator_clearance=3)  # 设定 操作人标识：操作人名称
    assert all(x["classification"] <= 1 for x in manifest["instances"])  # 执行调用：密级
    assert manifest["exportMeta"]["recipientClearance"] == 1 # 按业务契约完成当前步骤处理
    s.commit() # 调用 commit：提交事务落库


def test_export_higher_clearance_denied(db): # 调用 test_export_higher_clearance_denied：执行对应业务步骤
    from app.core.errors import ForbiddenError  # 引入 app.core.errors：提供本模块所需的基础能力
    from app.domain.services import subset_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    _seed_one_instance(s) # 按业务契约完成当前步骤处理
    row = subset_service.create(s, name="包", owner_id=1, user_name="u",  # 设定 row：操作人名称、名称
                                filters={"maxClearance": 1}, publish=True) # 设定 filters：保存当前步骤处理结果
    s.commit() # 调用 commit：提交事务落库
    with pytest.raises(ForbiddenError):  # 上下文管理：自动获取并释放资源
        subset_service.export(s, row["id"], recipient_clearance=3,  # 设定 导出：导出
                              user_id=1, user_name="u", creator_clearance=1)  # 设定 操作人标识：操作人名称
    s.rollback() # 调用 rollback：回滚事务


def test_impact_analyze_on_instance(db): # 调用 test_impact_analyze_on_instance：执行对应业务步骤
    from app.domain.services import impact_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    iid = _seed_one_instance(s) # 调用 _seed_one_instance：执行对应业务步骤
    res = impact_service.analyze(s, target_type="instance", target_id=iid, depth=2,  # 设定 res：关系终点、知识实例
                                 max_clearance=3, created_by=1)  # 设定 最高密级权限：最高密级权限
    assert res["analysisId"] > 0 # 按业务契约完成当前步骤处理
    assert res["affectedInstances"] >= 1 # 按业务契约完成当前步骤处理
    assert "AV-1" in res["affectedViews"] # 按业务契约完成当前步骤处理
    assert any(n["nid"] == 1 for n in res["nodes"]) # 调用 any：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库


def test_impact_depth_guard(db): # 调用 test_impact_depth_guard：执行对应业务步骤
    from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
    from app.domain.services import impact_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    with pytest.raises(BadRequestError):  # 上下文管理：自动获取并释放资源
        impact_service.analyze(s, target_type="ontology_node", target_id=1, depth=6, # 传入或设定 对应字段：本体节点表、关系终点
                               max_clearance=3, created_by=1)  # 设定 最高密级权限：最高密级权限

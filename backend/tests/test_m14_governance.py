"""M14 回归：中文主名称、候选确认冻结、实例修订、视图/图谱裁剪。"""
import os  # 引入 os：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import tempfile  # 引入 tempfile：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import pytest  # 引入 pytest：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, ConflictError  # 引入 app.core.errors：提供本模块所需的基础能力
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


def test_term_candidate_edit_confirm_freezes(db): # 调用 test_term_candidate_edit_confirm_freezes：执行对应业务步骤
    from app.domain.services import capabilities_service as svc  # 引入 app.domain.services：能力服务
    from app.infrastructure.repositories import capabilities_repo as repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

    s, _ = db # 传入 s, _ 参数
    tid = repo.create_term(s, canonical=" tactical mobility ", language="en", # 调用 create_term：执行对应业务步骤
                           definition=None, domain="Activities", classification=0,  # 设定 权威定义：密级、领域来源
                           alts=[], user_id=1, label_en="Tactical Mobility",  # 设定 alts：英文标签、操作人标识
                           workflow_status="candidate", source="extracted") # 设定 workflow_status：保存当前步骤处理结果
    with pytest.raises(ConflictError):  # 上下文管理：自动获取并释放资源
        svc.to_ontology(s, tid, 1, "tester", 3) # 调用 to_ontology：执行对应业务步骤

    with pytest.raises(BadRequestError):  # 上下文管理：自动获取并释放资源
        svc.update_term(s, tid, canonical="Tactical Mobility", label_en=None, # 传入或设定 对应字段：英文标签
                        definition=None, domain=None, user_id=1, user_name="tester",  # 设定 权威定义：操作人名称、操作人标识、领域来源
                        max_clearance=3)  # 设定 最高密级权限：最高密级权限

    updated = svc.update_term(s, tid, canonical="战术机动", label_en="Tactical Mobility",  # 设定 updated：英文标签
                              definition=None, domain="Activities", user_id=1,  # 设定 权威定义：操作人标识、领域来源
                              user_name="tester", max_clearance=3)  # 设定 操作人名称：最高密级权限
    assert updated["canonical"] == "战术机动" # 按业务契约完成当前步骤处理
    assert updated["label_en"] == "Tactical Mobility"  # 处理英文标签

    result = svc.confirm_term(s, tid, 1, "tester", 3)  # 设定 结果：结果
    assert result["frozen"] is True and result["ontologyNodeId"]  # 处理结果、冻结不可编辑
    node = s.execute(text("SELECT label_zh,label_en,frozen FROM ontology_node WHERE id=:n"),  # 设定 节点：本体节点表、中文标签、英文标签
                     {"n": result["ontologyNodeId"]}).mappings().first()  # 执行调用：结果
    assert node["label_zh"] == "战术机动"  # 处理中文标签、节点
    assert node["label_en"] == "Tactical Mobility"  # 处理英文标签、节点
    assert node["frozen"] == 1  # 处理冻结不可编辑、节点
    with pytest.raises(ConflictError):  # 上下文管理：自动获取并释放资源
        svc.update_term(s, tid, canonical="其他", label_en=None, definition=None, # 传入或设定 对应字段：权威定义、英文标签
                        domain=None, user_id=1, user_name="tester", max_clearance=3)  # 设定 领域来源：最高密级权限、操作人名称、操作人标识


def test_instance_patch_requires_chinese_label(db): # 调用 test_instance_patch_requires_chinese_label：执行对应业务步骤
    from app.domain.services import domain_ontology_service, instance_service  # 引入 app.domain.services：领域本体服务
    from app.infrastructure.repositories import instance_repo  # 引入 app.infrastructure.repositories：知识实例仓储

    s, _ = db # 传入 s, _ 参数
    domain_ontology_service.rebuild(s, user_id=1, user_name="tester")  # 设定 领域本体服务、操作人标识：操作人名称
    iid = instance_repo.promote(  # 设定 iid：知识实例仓储、提升为正式知识实例
        s, ontology_node_id=1, label="测试实例", label_en="Test Instance", layer="L1",  # 设定 本体节点锚点：英文标签、本体层级、中文字段标签映射
        source_channel="llm", confidence=0.8, version_id=None, result_id=None,  # 设定 抽取通道：版本归属、置信度、大模型通道
        classification=0, evidence_ids=[], node_links=[1], views=["AV-2"],  # 设定 密级：密级
        domains=["Activities"], tasks=["1.1.1"])  # 设定 领域来源集合：领域来源集合
    s.commit() # 调用 commit：提交事务落库
    with pytest.raises(BadRequestError):  # 上下文管理：自动获取并释放资源
        instance_service.patch_dimensions( # 调用 patch_dimensions：执行对应业务步骤
            s, iid, user_id=1, user_name="tester", max_clearance=3,  # 设定 操作人标识：最高密级权限、操作人名称
            node_links=None, views=None, domains=None, tasks=None,  # 设定 node_links：领域来源集合
            classification=None, label="English Only")  # 设定 密级：中文字段标签映射
    detail = instance_service.patch_dimensions( # 调用 patch_dimensions：执行对应业务步骤
        s, iid, user_id=1, user_name="tester", max_clearance=3,  # 设定 操作人标识：最高密级权限、操作人名称
        node_links=None, views=None, domains=None, tasks=None,  # 设定 node_links：领域来源集合
        classification=None, label="中文实例", label_en="Chinese Instance")  # 设定 密级：英文标签、中文字段标签映射
    assert detail["label"] == "中文实例" and detail["labelEn"] == "Chinese Instance"  # 处理英文标签、中文字段标签映射


def test_view_facets_and_subgraph(db): # 调用 test_view_facets_and_subgraph：执行对应业务步骤
    from app.domain.services import domain_ontology_service, projection_service  # 引入 app.domain.services：领域本体服务
    from app.infrastructure.repositories import capabilities_repo, instance_repo  # 引入 app.infrastructure.repositories：知识实例仓储

    s, _ = db # 传入 s, _ 参数
    built = domain_ontology_service.rebuild(s, user_id=1, user_name="tester")  # 设定 built：领域本体服务、操作人名称、操作人标识
    assert built["tasks"] > 0 # 按业务契约完成当前步骤处理
    iid = instance_repo.promote(  # 设定 iid：知识实例仓储、提升为正式知识实例
        s, ontology_node_id=1, label="测试", layer="L1", source_channel="llm",  # 设定 本体节点锚点：抽取通道、本体层级、中文字段标签映射
        confidence=0.8, version_id=None, result_id=None, classification=0,  # 设定 置信度：密级、版本归属
        evidence_ids=[], node_links=[1], views=["AV-2"], domains=["Activities"],  # 设定 evidence_ids：领域来源集合
        tasks=["1.1.1"]) # 设定 tasks：保存当前步骤处理结果
    s.commit() # 调用 commit：提交事务落库
    facets = projection_service.facets(s, 3) # 调用 facets：执行对应业务步骤
    assert "Activities" in facets["domains"]  # 处理领域来源集合
    sub = capabilities_repo.graph_subgraph(s, node_key="task:1.1.1", hops=2,  # 设定 sub：任务要素
                                           relations=[], max_clearance=3)  # 设定 relations：最高密级权限
    assert sub["root"] == "task:1.1.1"  # 处理任务要素
    assert sub["stats"]["nodes"] >= 1 # 按业务契约完成当前步骤处理
    filtered = capabilities_repo.graph_subgraph(s, node_key="task:1.1.1", hops=1,  # 设定 filtered：任务要素
                                                relations=["task_foundation"], max_clearance=3)  # 设定 relations：最高密级权限
    assert all(e["type"] == "task_foundation" for e in filtered["edges"]) # 调用 all：执行对应业务步骤

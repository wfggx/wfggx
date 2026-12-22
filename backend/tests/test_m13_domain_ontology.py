"""M13 回归：任务领域本体 → 抽取核对 → 复核提升任务维。"""
import json  # 引入 json：提供本模块所需的基础能力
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
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    yield s, engine # 按业务契约完成当前步骤处理
    s.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤
    Path(path).unlink(missing_ok=True) # 调用 unlink：执行对应业务步骤


def _now() -> str: # 调用 _now：执行对应业务步骤
    return "2026-01-01T00:00:00+00:00" # 返回当前计算或渲染结果


def test_domain_ontology_build_and_check(db): # 调用 test_domain_ontology_build_and_check：执行对应业务步骤
    from app.domain.services import domain_ontology_service as svc  # 引入 app.domain.services：领域本体服务

    s, _ = db # 传入 s, _ 参数
    built = svc.rebuild(s, user_id=1, user_name="tester")  # 设定 built：操作人名称、操作人标识
    assert built["tasks"] > 0, built # 按业务契约完成当前步骤处理
    stats = svc.stats(s) # 调用 stats：执行对应业务步骤
    assert stats["tasks"] == built["tasks"] # 按业务契约完成当前步骤处理
    assert stats["edges"]["TASK_SUBTASK"] > 0 # 按业务契约完成当前步骤处理
    assert stats["edges"]["TASK_FOUNDATION"] > 0 # 按业务契约完成当前步骤处理

    code = "1.1.1"  # 设定 编码：编码
    detail = svc.task_detail(s, code)  # 设定 detail：编码
    assert detail["task"]["task_code"] == code  # 处理ART 任务码、编码、任务要素
    assert detail["elements"], "任务应有七要素期望" # 按业务契约完成当前步骤处理

    full = svc.check_candidate(s, task_code=code,  # 设定 full：ART 任务码、编码
                               semantic_roles=[e["semantic_role"] for e in detail["elements"]])  # 设定 semantic_roles：语义角色码
    assert full["conforms"] is True and full["coverage"] == 1.0  # 处理七要素合规校验

    partial = svc.check_candidate(s, task_code=code, semantic_roles=["SR-99"])  # 设定 partial：ART 任务码、编码
    assert partial["conforms"] is False and partial["missingRoles"]  # 处理七要素合规校验

    unknown = svc.check_candidate(s, task_code="999.999", semantic_roles=[])  # 设定 unknown：ART 任务码
    assert unknown["status"] == "unknown_task"  # 处理状态


def test_promote_writes_task_dimension(db): # 调用 test_promote_writes_task_dimension：执行对应业务步骤
    """复核提升必须写入 instance_task / instance_view / instance_domain。"""
    from app.domain.services import domain_ontology_service as svc  # 引入 app.domain.services：领域本体服务
    from app.domain.services import review_service  # 引入 app.domain.services：候选复核提升服务

    s, _ = db # 传入 s, _ 参数
    svc.rebuild(s, user_id=1, user_name="tester")  # 设定 操作人标识：操作人名称
    now = _now() # 调用 _now：执行对应业务步骤
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "  # 处理密级、软删除时间、创建时间、更新时间、浏览器文档对象
        "VALUES('domain-test','h','txt',0,:n,:n,NULL)"), {"n": now})  # 执行调用：领域来源
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document_version(document_id,version_no,version_type,created_at) "  # 处理文档版本表、文档归属、创建时间
        "VALUES(1,1,'original',:n)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    pid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,char_end,created_at,updated_at) "  # 处理文档归属、版本归属、字符起始偏移、创建时间、更新时间
        "VALUES(1,1,0,1,'ART 1.1.1 test',0,14,:n,:n)"), {"n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    jid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO extraction_job(document_id,version_id,status,idempotency_key,created_at) "  # 处理幂等键、抽取任务表、文档归属、版本归属、创建时间
        "VALUES(1,1,'done','m13-test',:n)"), {"n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    payload = {  # 设定 结构化载荷：结构化载荷
        "label": "ART 1.1.1 TEST TASK INSTANCE",  # 处理中文字段标签映射
        "semantic_roles": ["SR-01", "SR-02"], # 映射 semantic_roles → ["SR-01", "SR-02"]，用于筛选与中文展示
        "ontology_node_id": 1,  # 处理本体节点锚点
        "taskCode": "1.1.1", # 映射 taskCode → 1.1.1，用于筛选与中文展示
        "domainCheck": { # 映射 domainCheck → {，用于筛选与中文展示
            "taskCode": "1.1.1", "expectedRoles": ["SR-01", "SR-02"], # 映射 taskCode → 1.1.1", "expectedRoles": ["SR-01", "SR-02"]，用于筛选与中文展示
            "observedRoles": ["SR-01", "SR-02"], "missingRoles": [], # 映射 observedRoles → ["SR-01", "SR-02"], "missingRoles": []，用于筛选与中文展示
            "coverage": 1.0, "conforms": True,  # 处理七要素合规校验
        },
    }
    rid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO extraction_result(job_id,para_id,source_channel,provider,confidence,"  # 处理抽取候选结果表、抽取通道、置信度
        "payload_json,conforms,created_at) VALUES(:j,:p,'llm','rule',0.8,:pl,1,:n)"),  # 处理创建时间、七要素合规校验、规则通道、大模型通道
        {"j": jid, "p": pid, "pl": json.dumps(payload, ensure_ascii=False), "n": now}).lastrowid  # 设定 结构化载荷：结构化载荷
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO evidence(result_id,paragraph_id,quote,char_start,char_end,page_no,created_at) "  # 处理字符起始偏移、创建时间、证据锚点、字符结束偏移
        "VALUES(:r,:p,'ART 1.1.1',0,9,1,:n)"), {"r": rid, "p": pid, "n": now}) # 调用 VALUES：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库

    iid = review_service.promote_result(  # 设定 iid：候选复核提升服务
        s, {"id": rid, "payload_json": json.dumps(payload, ensure_ascii=False)},  # 设定 结构化载荷：结构化载荷
        classification=0, version_id=None)  # 设定 密级：版本归属
    s.commit() # 调用 commit：提交事务落库

    tasks = [r[0] for r in s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT task_code FROM instance_task WHERE instance_id=:i"), {"i": iid}).all()]  # 设定 ART 任务码：ART 任务码
    assert "1.1.1" in tasks, tasks # 按业务契约完成当前步骤处理
    views = [r[0] for r in s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT view_code FROM instance_view WHERE instance_id=:i"), {"i": iid}).all()]  # 设定 DoDAF 视图码：DoDAF 视图码
    assert "OV-5a" in views, views # 按业务契约完成当前步骤处理
    groups = [r[0] for r in s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT domain_group FROM instance_domain WHERE instance_id=:i"), {"i": iid}).all()] # 调用 all：执行对应业务步骤
    assert groups, "任务映射应产出领域归属" # 按业务契约完成当前步骤处理
    nodes = [r[0] for r in s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": iid}).all()]  # 设定 本体节点锚点：本体节点锚点
    art_node = s.execute(text( # 调用 text：执行对应业务步骤
        "SELECT id FROM ontology_node WHERE code='ART-1.1.1'")).scalar_one()  # 设定 本体节点表、编码：本体节点表、编码
    assert art_node in nodes, (art_node, nodes) # 按业务契约完成当前步骤处理

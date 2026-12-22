"""M8 单测：八段进度 / 证据可定位 / 四维完整率 / 验证数据残留检测。"""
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


def test_eight_stages_shape(db): # 调用 test_eight_stages_shape：执行对应业务步骤
    from app.domain.services import acceptance_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    stages = acceptance_service.eight_stages(s) # 调用 eight_stages：执行对应业务步骤
    assert len(stages) == 8 # 调用 len：获取集合长度
    assert all(set(x.keys()) == {"stage", "metricKey", "count"} for x in stages) # 调用 keys：执行对应业务步骤
    assert stages[0]["stage"].startswith("段1") # 调用 startswith：执行对应业务步骤


def test_evidence_traceability_locates_quote(db): # 调用 test_evidence_traceability_locates_quote：执行对应业务步骤
    from app.domain.services import acceptance_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    now = "2026-01-01T00:00:00+00:00" # 设定 now：保存当前步骤处理结果
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "  # 处理密级、软删除时间、创建时间、更新时间、浏览器文档对象
        "VALUES('d','h','txt',0,:n,:n,NULL)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    vid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document_version(document_id,version_no,version_type,created_at) "  # 处理文档版本表、文档归属、创建时间
        "VALUES(1,1,'original',:n)"), {"n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    pid = s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,char_end,created_at,updated_at) "  # 处理文档归属、版本归属、字符起始偏移、创建时间、更新时间
        "VALUES(1,:v,0,1,'联合部队统一指挥',0,8,:n,:n)"), {"v": vid, "n": now}).lastrowid # 调用 VALUES：执行对应业务步骤
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO evidence(paragraph_id,quote,page_no,char_start,char_end,created_at) "  # 处理字符起始偏移、创建时间、证据锚点、字符结束偏移
        "VALUES(:p,'联合部队',1,0,4,:n)"), {"p": pid, "n": now}) # 调用 VALUES：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库
    rep = acceptance_service.evidence_traceability(s) # 调用 evidence_traceability：执行对应业务步骤
    assert rep["total"] == 1 and rep["locatable"] == 1 and rep["rate"] == 1.0  # 处理总条数


def test_dimension_completeness(db): # 调用 test_dimension_completeness：执行对应业务步骤
    from app.domain.services import acceptance_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    now = "2026-01-01T00:00:00+00:00" # 设定 now：保存当前步骤处理结果
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO instance(ontology_node_id,label,layer,source_channel,review_status,classification,"  # 处理本体节点锚点、密级、抽取通道、复核状态、知识实例
        "lifecycle_state,created_at,updated_at) VALUES(1,'x','L1','llm','approved',0,'approved',:n,:n)"),  # 处理创建时间、更新时间、大模型通道
        {"n": now}) # 按业务契约完成当前步骤处理
    s.commit() # 调用 commit：提交事务落库
    rep = acceptance_service.dimension_completeness(s) # 调用 dimension_completeness：执行对应业务步骤
    assert rep["total"] == 1 and rep["complete"] == 0 and rep["rate"] == 0.0  # 处理总条数


def test_verification_residue_detects_markers(db): # 调用 test_verification_residue_detects_markers：执行对应业务步骤
    from app.domain.services import acceptance_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    now = "2026-01-01T00:00:00+00:00" # 设定 now：保存当前步骤处理结果
    s.execute(text( # 调用 text：执行对应业务步骤
        "INSERT INTO document(title,file_hash,fmt,classification,created_at,updated_at,deleted_at) "  # 处理密级、软删除时间、创建时间、更新时间、浏览器文档对象
        "VALUES('M4M5测试条令','h','txt',0,:n,:n,NULL)"), {"n": now}) # 调用 VALUES：执行对应业务步骤
    s.commit() # 调用 commit：提交事务落库
    rep = acceptance_service.verification_residue(s) # 调用 verification_residue：执行对应业务步骤
    assert not rep["clean"] and len(rep["residue"]) == 1 # 调用 len：获取集合长度


def test_full_report_returns_gonogo(db): # 调用 test_full_report_returns_gonogo：执行对应业务步骤
    from app.domain.services import acceptance_service  # 引入 app.domain.services：提供本模块所需的基础能力
    s, _ = db # 传入 s, _ 参数
    rep = acceptance_service.report(s) # 调用 report：执行对应业务步骤
    assert rep["goNoGo"] in ("GO", "NO-GO") # 调用 in：执行对应业务步骤
    assert rep["passed"] + (rep["total"] - rep["passed"]) == rep["total"]  # 处理总条数
    assert any(c["name"] == "语义资产种子断言" and c["passed"] for c in rep["checks"])  # 执行调用：名称

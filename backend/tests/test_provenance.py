"""多维数据来源服务单测。"""
import pytest  # 引入 pytest：提供本模块所需的基础能力
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import provenance_service as svc  # 引入 app.domain.services：九维来源服务


def _mkdb(tmp_path): # 调用 _mkdb：执行对应业务步骤
    from sqlalchemy import create_engine  # 引入 sqlalchemy：提供本模块所需的基础能力
    from app.db.migrate import migrate  # 引入 app.db.migrate：提供本模块所需的基础能力
    eng = create_engine(f"sqlite:///{tmp_path}/prov.db", connect_args={"check_same_thread": False}) # 调用 create_engine：执行对应业务步骤
    migrate(eng) # 调用 migrate：执行对应业务步骤
    return sessionmaker(bind=eng)(), eng # 调用 sessionmaker：执行对应业务步骤


def _seed(db): # 调用 _seed：执行对应业务步骤
    db.execute(text("INSERT INTO document(id,title,doc_no,classification,file_hash,fmt,created_at,updated_at) "  # 写入数据库：密级、创建时间、更新时间、浏览器文档对象、标题
                    "VALUES(1,'条令A','ATP 3-21',0,'h1','txt','2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO document_version(id,document_id,version_no,version_type,created_at) "  # 写入数据库：文档版本表、文档归属、创建时间
                    "VALUES(1,1,1,'original','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO paragraph(id,document_id,version_id,para_index,text,page_no,char_start,char_end,created_at,updated_at) "  # 写入数据库：文档归属、版本归属、字符起始偏移、创建时间、更新时间
                    "VALUES(1,1,1,1,'机动是…',3,0,4,'2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO ontology_node(id,iri,label_zh,layer,source_ref,created_at) "  # 写入数据库：本体节点表、创建时间、中文标签、本体层级
                    "VALUES(1,'urn:o:1','机动','L1','FM 3-0','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO term(id,source,canonical,language,domain,created_at,updated_at) "  # 写入数据库：创建时间、更新时间、领域来源、运行术语库
                    "VALUES(1,'extracted','机动','zh','机动','2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO term_ontology_link(term_id,ontology_node_id,link_type,created_at) "  # 写入数据库：术语与本体节点关联表、本体节点锚点、创建时间
                    "VALUES(1,1,'realizes','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO extraction_job(id,document_id,version_id,status,idempotency_key,created_at) "  # 写入数据库：幂等键、抽取任务表、文档归属、版本归属、创建时间
                    "VALUES(1,1,1,'done','idem-1','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO extraction_result(id,job_id,para_id,source_channel,provider,confidence,payload_json,created_at) "  # 写入数据库：抽取候选结果表、抽取通道、置信度、创建时间
                    "VALUES(1,1,1,'llm','ollama',0.9,'{}','2026-01-01')"))  # 执行调用：大模型通道
    db.execute(text("INSERT INTO instance(id,ontology_node_id,label,layer,source_channel,confidence,"  # 写入数据库：本体节点锚点、抽取通道、置信度、知识实例、本体层级
                    "review_status,classification,lifecycle_state,version_id,result_id,created_at,updated_at) "  # 处理密级、复核状态、版本归属、创建时间、更新时间
                    "VALUES(1,1,'实施战术部署','L1','llm',0.9,'approved',0,'candidate',1,1,'2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    db.execute(text("INSERT INTO evidence(id,paragraph_id,quote,char_start,char_end,page_no,source_hash,created_at) "  # 写入数据库：字符起始偏移、创建时间、证据锚点、字符结束偏移
                    "VALUES(1,1,'机动是…',0,4,3,'hash1','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    db.execute(text("INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(1,1)"))  # 写入数据库：按业务条件操作真实数据
    db.execute(text("INSERT INTO audit_log(actor_name,action,resource_type,resource_id,created_at) "  # 写入数据库：创建时间、审计日志表、动作要素
                    "VALUES('admin','人工修订','instance','1','2026-01-02')"))  # 执行调用：知识实例
    db.commit()  # 提交事务，使本次变更与审计记录原子落库


def test_instance_sources_multi_dim(tmp_path): # 调用 test_instance_sources_multi_dim：执行对应业务步骤
    db, _ = _mkdb(tmp_path) # 调用 _mkdb：执行对应业务步骤
    _seed(db) # 调用 _seed：执行对应业务步骤
    r = svc.instance_sources(db, 1, 0) # 调用 instance_sources：执行对应业务步骤
    dims = [s["dim"] for s in r["sources"]] # 设定 dims：保存当前步骤处理结果
    assert "来源文档" in dims # 按业务契约完成当前步骤处理
    assert "文档版本" in dims # 按业务契约完成当前步骤处理
    assert "抽取通道" in dims # 按业务契约完成当前步骤处理
    assert "抽取模型" in dims # 按业务契约完成当前步骤处理
    assert "证据锚点" in dims # 按业务契约完成当前步骤处理
    assert "本体锚点" in dims # 按业务契约完成当前步骤处理
    assert "人工修订" in dims # 按业务契约完成当前步骤处理
    ev = [s for s in r["sources"] if s["dim"] == "证据锚点"][0] # 设定 ev：保存当前步骤处理结果
    assert ev["extra"]["pageNo"] == 3 # 按业务契约完成当前步骤处理


def test_ontology_sources(tmp_path): # 调用 test_ontology_sources：执行对应业务步骤
    db, _ = _mkdb(tmp_path) # 调用 _mkdb：执行对应业务步骤
    _seed(db) # 调用 _seed：执行对应业务步骤
    r = svc.ontology_sources(db, 1, 0) # 调用 ontology_sources：执行对应业务步骤
    dims = [s["dim"] for s in r["sources"]] # 设定 dims：保存当前步骤处理结果
    assert "来源引用" in dims # 按业务契约完成当前步骤处理
    assert "本体层级" in dims # 按业务契约完成当前步骤处理
    assert "来源术语" in dims # 按业务契约完成当前步骤处理


def test_term_sources(tmp_path): # 调用 test_term_sources：执行对应业务步骤
    db, _ = _mkdb(tmp_path) # 调用 _mkdb：执行对应业务步骤
    _seed(db) # 调用 _seed：执行对应业务步骤
    r = svc.term_sources(db, 1, 0) # 调用 term_sources：执行对应业务步骤
    dims = [s["dim"] for s in r["sources"]] # 设定 dims：保存当前步骤处理结果
    assert "术语来源" in dims # 按业务契约完成当前步骤处理
    assert "本体归属" in dims # 按业务契约完成当前步骤处理


def test_null_placeholder_filtered(tmp_path): # 调用 test_null_placeholder_filtered：执行对应业务步骤
    """来源中字符串 'null' 占位不应作为有效值出现在结果里。"""
    db, _ = _mkdb(tmp_path) # 调用 _mkdb：执行对应业务步骤
    _seed(db) # 调用 _seed：执行对应业务步骤
    r = svc.ontology_sources(db, 1, 0) # 调用 ontology_sources：执行对应业务步骤
    blob = str(r["sources"]) # 调用 str：转换为字符串
    assert "Activity · 处理" not in blob # 按业务契约完成当前步骤处理
    # data_group 为真实值 Activity，source_ref 为 FM 3-0，均有效
    assert any("FM 3-0" in s["ref"] or "FM 3-0" in s["detail"] for s in r["sources"])


def test_not_found(tmp_path): # 调用 test_not_found：执行对应业务步骤
    db, _ = _mkdb(tmp_path) # 调用 _mkdb：执行对应业务步骤
    with pytest.raises(NotFoundError):  # 上下文管理：自动获取并释放资源
        svc.instance_sources(db, 999, 0) # 调用 instance_sources：执行对应业务步骤

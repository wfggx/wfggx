"""多维数据来源服务单测。"""
import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.core.errors import NotFoundError
from app.domain.services import provenance_service as svc


def _mkdb(tmp_path):
    from sqlalchemy import create_engine
    from app.db.migrate import migrate
    eng = create_engine(f"sqlite:///{tmp_path}/prov.db", connect_args={"check_same_thread": False})
    migrate(eng)
    return sessionmaker(bind=eng)(), eng


def _seed(db):
    db.execute(text("INSERT INTO document(id,title,doc_no,classification,file_hash,fmt,created_at,updated_at) "
                    "VALUES(1,'条令A','ATP 3-21',0,'h1','txt','2026-01-01','2026-01-01')"))
    db.execute(text("INSERT INTO document_version(id,document_id,version_no,version_type,created_at) "
                    "VALUES(1,1,1,'original','2026-01-01')"))
    db.execute(text("INSERT INTO paragraph(id,document_id,version_id,para_index,text,page_no,char_start,char_end,created_at,updated_at) "
                    "VALUES(1,1,1,1,'机动是…',3,0,4,'2026-01-01','2026-01-01')"))
    db.execute(text("INSERT INTO ontology_node(id,iri,label_zh,layer,source_ref,created_at) "
                    "VALUES(1,'urn:o:1','机动','L1','FM 3-0','2026-01-01')"))
    db.execute(text("INSERT INTO term(id,source,canonical,language,domain,created_at,updated_at) "
                    "VALUES(1,'extracted','机动','zh','机动','2026-01-01','2026-01-01')"))
    db.execute(text("INSERT INTO term_ontology_link(term_id,ontology_node_id,link_type,created_at) "
                    "VALUES(1,1,'realizes','2026-01-01')"))
    db.execute(text("INSERT INTO extraction_job(id,document_id,version_id,status,idempotency_key,created_at) "
                    "VALUES(1,1,1,'done','idem-1','2026-01-01')"))
    db.execute(text("INSERT INTO extraction_result(id,job_id,para_id,source_channel,provider,confidence,payload_json,created_at) "
                    "VALUES(1,1,1,'llm','ollama',0.9,'{}','2026-01-01')"))
    db.execute(text("INSERT INTO instance(id,ontology_node_id,label,layer,source_channel,confidence,"
                    "review_status,classification,lifecycle_state,version_id,result_id,created_at,updated_at) "
                    "VALUES(1,1,'实施战术部署','L1','llm',0.9,'approved',0,'candidate',1,1,'2026-01-01','2026-01-01')"))
    db.execute(text("INSERT INTO evidence(id,paragraph_id,quote,char_start,char_end,page_no,source_hash,created_at) "
                    "VALUES(1,1,'机动是…',0,4,3,'hash1','2026-01-01')"))
    db.execute(text("INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(1,1)"))
    db.execute(text("INSERT INTO audit_log(actor_name,action,resource_type,resource_id,created_at) "
                    "VALUES('admin','人工修订','instance','1','2026-01-02')"))
    db.commit()


def test_instance_sources_multi_dim(tmp_path):
    db, _ = _mkdb(tmp_path)
    _seed(db)
    r = svc.instance_sources(db, 1, 0)
    dims = [s["dim"] for s in r["sources"]]
    assert "来源文档" in dims
    assert "文档版本" in dims
    assert "抽取通道" in dims
    assert "抽取模型" in dims
    assert "证据锚点" in dims
    assert "本体锚点" in dims
    assert "人工修订" in dims
    ev = [s for s in r["sources"] if s["dim"] == "证据锚点"][0]
    assert ev["extra"]["pageNo"] == 3


def test_ontology_sources(tmp_path):
    db, _ = _mkdb(tmp_path)
    _seed(db)
    r = svc.ontology_sources(db, 1, 0)
    dims = [s["dim"] for s in r["sources"]]
    assert "来源引用" in dims
    assert "本体层级" in dims
    assert "来源术语" in dims


def test_term_sources(tmp_path):
    db, _ = _mkdb(tmp_path)
    _seed(db)
    r = svc.term_sources(db, 1, 0)
    dims = [s["dim"] for s in r["sources"]]
    assert "术语来源" in dims
    assert "本体归属" in dims


def test_null_placeholder_filtered(tmp_path):
    """来源中字符串 'null' 占位不应作为有效值出现在结果里。"""
    db, _ = _mkdb(tmp_path)
    _seed(db)
    r = svc.ontology_sources(db, 1, 0)
    blob = str(r["sources"])
    assert "Activity · 处理" not in blob
    # data_group 为真实值 Activity，source_ref 为 FM 3-0，均有效
    assert any("FM 3-0" in s["ref"] or "FM 3-0" in s["detail"] for s in r["sources"])


def test_not_found(tmp_path):
    db, _ = _mkdb(tmp_path)
    with pytest.raises(NotFoundError):
        svc.instance_sources(db, 999, 0)

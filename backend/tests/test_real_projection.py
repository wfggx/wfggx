"""M37：52 视图真实数据投影与真实实例关系测试。"""
from __future__ import annotations  # 延迟注解求值

from sqlalchemy import create_engine, text  # 建内存库与执行 SQL
from sqlalchemy.orm import sessionmaker  # 会话工厂

from app.domain.services import instance_relation_service as rel_svc  # 真实实例关系
from app.domain.services import projection_service  # 视图投影服务
from app.domain.services import view_service  # 视图列表服务

# 用于单测的最小真实结构（数据均来自真实库列定义，无演示文案）
_SCHEMA = """
CREATE TABLE dodaf_view(id INTEGER PRIMARY KEY, code TEXT UNIQUE, viewpoint_id INT, sort_order INT,
  name_zh TEXT, name_en TEXT, definition TEXT,
  question_zh TEXT, coverage TEXT, coverage_label TEXT, kind TEXT, mode TEXT,
  why_gap TEXT, need_source TEXT, related TEXT, cap INT);
CREATE TABLE view_node_edit(id INTEGER PRIMARY KEY, view_code TEXT, node_id TEXT, label TEXT,
  kind TEXT, group_name TEXT, x REAL, y REAL, deleted INT, size REAL, color TEXT);
CREATE TABLE view_edge_edit(id INTEGER PRIMARY KEY, view_code TEXT, source TEXT, target TEXT,
  relation TEXT, deleted INT);
CREATE TABLE view_display_config(view_code TEXT PRIMARY KEY, config_json TEXT);
CREATE TABLE instance(id INTEGER PRIMARY KEY, label TEXT, label_en TEXT, ontology_node_id INT,
  layer TEXT, classification INT, lifecycle_state TEXT, confidence REAL,
  source_channel TEXT, deleted_at TEXT, element_type TEXT);
CREATE TABLE instance_view(instance_id INT, view_code TEXT);
CREATE TABLE instance_node_link(instance_id INT, ontology_node_id INT);
CREATE TABLE instance_evidence(instance_id INT, evidence_id INT);
CREATE TABLE evidence(id INTEGER PRIMARY KEY, paragraph_id INT, quote TEXT, page_no INT);
CREATE TABLE paragraph(id INTEGER PRIMARY KEY, page_no INT, version_id INT);
CREATE TABLE ontology_node(id INTEGER PRIMARY KEY, code TEXT, label_zh TEXT, label_en TEXT,
  layer TEXT, data_group TEXT, semantic_role TEXT, definition TEXT, source_ref TEXT, frozen INT);
CREATE TABLE ontology_edge(id INTEGER PRIMARY KEY, source_id INT, target_id INT,
  relation_code TEXT, impl_status TEXT, source_ref TEXT);
CREATE TABLE instance_relation(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id INT, target_id INT,
  relation_code TEXT NOT NULL, source_ref TEXT NOT NULL, confidence REAL NOT NULL DEFAULT 0.5,
  created_at TEXT NOT NULL, UNIQUE(source_id,target_id,relation_code));
CREATE TABLE instance_relation_edit(view_code TEXT, source_id INT, target_id INT,
  relation_code TEXT, deleted INT);
CREATE TABLE instance_task(instance_id INT, task_code TEXT);
CREATE TABLE domain_ontology_task(task_code TEXT, parent_code TEXT, level INT,
  title_zh TEXT, title_en TEXT, semantic_roles_json TEXT);
CREATE TABLE document(id INTEGER PRIMARY KEY, title TEXT, doc_no TEXT, effective_from TEXT);
CREATE TABLE document_version(id INTEGER PRIMARY KEY, document_id INT, version_no INT);
CREATE TABLE view_edit(view_code TEXT, blueprint_json TEXT);
"""


def _db():  # 构造最小内存库
    eng = create_engine("sqlite:///:memory:")  # 内存引擎
    with eng.begin() as conn:  # 初始化 schema
        for stmt in _SCHEMA.strip().split(";"):  # 逐条建表
            if stmt.strip():  # 跳过空语句
                conn.execute(text(stmt))  # 执行建表
        conn.execute(text(  # 插入两个本体节点
            "INSERT INTO ontology_node VALUES(1,'C1','目标','Goal','L0','Goals','SR-01','d','r',1),"
            "(2,'C2','能力','Capability','L0','Capability','SR-02','d','r',1)"))  # 完成插入
        conn.execute(text("INSERT INTO ontology_edge VALUES(10,1,2,'R11','implemented','DM2契约')"))  # 本体边：执行
        conn.execute(text(  # 插入两个真实实例
            "INSERT INTO instance VALUES(101,'机动','Maneuver',1,'L1',0,'approved',0.9,'rule',NULL,'entity'),"
            "(102,'部署','Deployment',2,'L1',0,'approved',0.9,'rule',NULL,'action')"))  # 完成插入
        conn.execute(text("INSERT INTO instance_view VALUES(101,'OV-5b'),(102,'OV-5b')"))  # 视图归属
        conn.execute(text("INSERT INTO instance_node_link VALUES(101,1),(102,2)"))  # 本体锚点
        conn.execute(text("INSERT INTO paragraph VALUES(9,3,1)"))  # 真实段落
        conn.execute(text("INSERT INTO evidence VALUES(1,9,'机动与部署',3)"))  # 证据
        conn.execute(text("INSERT INTO instance_evidence VALUES(101,1),(102,1)"))  # 实例证据
        conn.execute(text("INSERT INTO dodaf_view VALUES(1,'OV-5b',1,1,'活动流','Flow','d','q','data','严格对应','graph','flow',NULL,NULL,NULL,60)"))  # 视图定义
        conn.execute(text("INSERT INTO view_display_config VALUES('OV-5b','{\"mode\":\"chain\"}')"))  # 展示配置
    return sessionmaker(bind=eng)()  # 返回会话


def test_rebuild_creates_traceable_relations():  # 关系可追溯性
    db = _db()  # 构造测试库
    stats = rel_svc.rebuild(db)  # 构建真实关系
    rows = db.execute(text("SELECT relation_code,source_ref FROM instance_relation ORDER BY relation_code")).all()  # 读取关系
    assert stats["total"] >= 2  # 至少两条关系
    assert any(r[0] == "CO_OCCUR" and r[1] == "evidence:paragraph:9" for r in rows)  # 证据共现可追溯
    assert any(r[0] == "R11" and "ontology_edge:10" in r[1] and "evidence:paragraph:9" in r[1]
               for r in rows)  # 证据门控本体派生关系可追溯
    db.close()  # 关闭会话


def test_meta_relation_not_expanded_to_instance_pairs():  # 类级元关系不得展开为实例关系
    db = _db()  # 构造测试库
    db.execute(text("INSERT INTO ontology_edge VALUES(11,1,2,'R01','implemented','DM2契约')"))  # 类级实例化边
    db.commit()  # 提交本体边
    stats = rel_svc.rebuild(db)  # 构建真实关系
    rows = db.execute(text("SELECT relation_code,source_ref FROM instance_relation")).all()  # 读取关系
    assert stats["evidenceGated"] is True  # 全部关系有证据门控
    assert not any(r[0] == "R01" for r in rows)  # 元关系不展开
    assert all(str(r[1]).startswith("evidence:") for r in rows)  # 全部关系有段落证据
    db.close()  # 关闭会话


def test_projection_has_no_demo_fallback():  # 不返回演示数据
    db = _db()  # 构造测试库
    rel_svc.rebuild(db)  # 先构建关系
    p = projection_service.projection(db, "OV-5b", 3)  # 投影活动流视图
    assert p["dataSource"] == "real"  # 标注真实来源
    assert p["instanceCount"] == 2  # 真实实例数
    assert p["relationCount"] >= 2  # 真实关系数
    assert "演示数据" not in str(p)  # 不出现演示数据标记
    assert len(p["data"]["nodes"]) == 2  # 节点来自真实实例
    assert any(l["relation"] == "CO_OCCUR" for l in p["data"]["links"])  # 边来自真实关系
    db.close()  # 关闭会话


def test_view_list_includes_real_counts():  # 列表带真实计数
    db = _db()  # 构造测试库
    rel_svc.rebuild(db)  # 构建关系
    views = view_service.views(db, None, None)  # 视图列表
    assert len(views) == 1  # 单个测试视图
    assert views[0]["instanceCount"] == 2  # 真实实例数
    assert views[0]["relationCount"] >= 2  # 真实关系数
    db.close()  # 关闭会话

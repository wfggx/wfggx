"""实例范围过滤与重复/冲突检测单测。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

from app.db.migrate import migrate  # noqa: E402
from app.domain.services import instance_dedup_service as dedup  # noqa: E402
from app.infrastructure.repositories import instance_repo  # noqa: E402


def _db(tmp_path): # 调用 _db：执行对应业务步骤
    engine = create_engine(f"sqlite:///{tmp_path / 'dedup.db'}", # 调用 create_engine：执行对应业务步骤
                           connect_args={"check_same_thread": False}) # 设定 connect_args：保存当前步骤处理结果
    migrate(engine) # 调用 migrate：执行对应业务步骤
    s = sessionmaker(bind=engine)() # 调用 sessionmaker：执行对应业务步骤
    s.execute(text("INSERT INTO document(id,title,doc_no,file_hash,fmt,created_at,updated_at) "  # 处理创建时间、更新时间、浏览器文档对象、标题
                   "VALUES(1,'条令A','FM 1-1','h1','txt','2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO document_version(id,document_id,version_no,version_type,created_at) "  # 处理文档版本表、文档归属、创建时间
                   "VALUES(1,1,1,'original','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO paragraph(id,document_id,version_id,para_index,page_no,text,"  # 处理文档归属、版本归属
                   "char_start,char_end,created_at,updated_at) "  # 处理字符起始偏移、创建时间、更新时间、字符结束偏移
                   "VALUES(1,1,1,1,1,'测试段落',0,4,'2026-01-01','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,layer,created_at) "  # 处理本体节点表、创建时间、中文标签、本体层级、编码
                   "VALUES(1,'T-1','kg:T-1','本体一','L1','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO ontology_node(id,code,iri,label_zh,layer,created_at) "  # 处理本体节点表、创建时间、中文标签、本体层级、编码
                   "VALUES(2,'T-2','kg:T-2','本体二','L1','2026-01-01')")) # 调用 VALUES：执行对应业务步骤
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "  # 处理本体节点锚点、抽取通道、创建时间、更新时间、知识实例
                   "VALUES(1,1,'空中机动','llm','2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    s.execute(text("INSERT INTO instance(id,ontology_node_id,label,source_channel,created_at,updated_at) "  # 处理本体节点锚点、抽取通道、创建时间、更新时间、知识实例
                   "VALUES(2,1,'空中机动','llm','2026-01-01','2026-01-01')"))  # 执行调用：大模型通道
    s.commit() # 调用 commit：提交事务落库
    return s, engine # 返回当前计算或渲染结果


def test_scan_and_merge_duplicate(tmp_path): # 调用 test_scan_and_merge_duplicate：执行对应业务步骤
    db, engine = _db(tmp_path) # 调用 _db：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        for eid in (1, 2):  # 遍历处理：eid in (1, 2):，逐项执行下方逻辑
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT INTO evidence(id,paragraph_id,quote,char_start,char_end,page_no,created_at) "  # 处理字符起始偏移、创建时间、证据锚点、字符结束偏移
                "VALUES(:i,1,'证据',0,2,1,'2026-01-01')"), {"i": eid}) # 调用 VALUES：执行对应业务步骤
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"), # 调用 VALUES：执行对应业务步骤
                {"i": 1, "e": eid}) # 按业务契约完成当前步骤处理
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"), # 调用 VALUES：执行对应业务步骤
                {"i": 2, "e": eid}) # 按业务契约完成当前步骤处理
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
        scanned = dedup.scan(db, max_clearance=3, user_id=1)  # 设定 scanned：最高密级权限、操作人标识
        assert scanned["scanned"] == 2 # 按业务契约完成当前步骤处理
        items = dedup.list_candidates(db)["items"]  # 接收数据条目入参，供本步骤按该维度处理
        assert items and items[0]["type"] == "duplicate"  # 处理数据条目
        assert items[0]["evidence_overlap"] == 2  # 处理数据条目
        dedup.decide(db, int(items[0]["id"]), decision="merge", user_id=1, user_name="admin")  # 设定 数据条目：操作人名称、操作人标识
        assert db.execute(text("SELECT deleted_at FROM instance WHERE id=2")).scalar_one()  # 执行调用：软删除时间、知识实例
        assert db.execute(text("SELECT COUNT(*) FROM instance_evidence WHERE instance_id=2")).scalar_one() == 0 # 调用 scalar_one：执行对应业务步骤
        assert db.execute(text("SELECT COUNT(*) FROM instance_evidence WHERE instance_id=1")).scalar_one() == 2 # 调用 scalar_one：执行对应业务步骤
    finally:  # 执行收尾清理，确保资源释放与状态一致
        db.close(); engine.dispose() # 调用 dispose：执行对应业务步骤


def test_scan_conflict_different_ontology(tmp_path): # 调用 test_scan_conflict_different_ontology：执行对应业务步骤
    db, engine = _db(tmp_path) # 调用 _db：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        db.execute(text("UPDATE instance SET ontology_node_id=2 WHERE id=2"))  # 写入数据库：本体节点锚点、知识实例
        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "INSERT INTO evidence(id,paragraph_id,quote,char_start,char_end,page_no,created_at) "  # 处理字符起始偏移、创建时间、证据锚点、字符结束偏移
            "VALUES(1,1,'证据',0,2,1,'2026-01-01')")) # 调用 VALUES：执行对应业务步骤
        for iid in (1, 2):  # 遍历处理：iid in (1, 2):，逐项执行下方逻辑
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT INTO instance_evidence(instance_id,evidence_id) VALUES(:i,1)"), {"i": iid}) # 调用 VALUES：执行对应业务步骤
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
        dedup.scan(db, max_clearance=3, user_id=1)  # 设定 最高密级权限：操作人标识
        items = dedup.list_candidates(db)["items"]  # 接收数据条目入参，供本步骤按该维度处理
        assert items and items[0]["type"] == "conflict"  # 处理冲突检测、数据条目
    finally:  # 执行收尾清理，确保资源释放与状态一致
        db.close(); engine.dispose() # 调用 dispose：执行对应业务步骤


def test_document_scope_filter(tmp_path): # 调用 test_document_scope_filter：执行对应业务步骤
    db, engine = _db(tmp_path) # 调用 _db：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        db.execute(text("UPDATE instance SET version_id=1 WHERE id=1"))  # 写入数据库：版本归属、知识实例
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
        rows, total = instance_repo.search(db, max_clearance=3, view_code=None, node_id=None,  # 设定 总条数：最高密级权限、知识实例仓储、DoDAF 视图码
                                           domain_group=None, task_code=None, q=None,  # 设定 domain_group：ART 任务码
                                           review_status=None, lifecycle_state=None,  # 设定 复核状态：复核状态
                                           document_id=1, limit=50, offset=0)  # 设定 文档归属：偏移量、分页上限
        assert total == 1 and rows[0]["id"] == 1 and rows[0]["document_title"] == "条令A"  # 处理总条数
        _, total2 = instance_repo.search(db, max_clearance=3, view_code=None, node_id=None,  # 设定 _, total2：最高密级权限、知识实例仓储、DoDAF 视图码
                                         domain_group=None, task_code=None, q=None,  # 设定 domain_group：ART 任务码
                                         review_status=None, lifecycle_state=None,  # 设定 复核状态：复核状态
                                         document_id=999, limit=50, offset=0)  # 设定 文档归属：偏移量、分页上限
        assert total2 == 0 # 按业务契约完成当前步骤处理
    finally:  # 执行收尾清理，确保资源释放与状态一致
        db.close(); engine.dispose() # 调用 dispose：执行对应业务步骤

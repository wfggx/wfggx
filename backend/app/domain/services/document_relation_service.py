"""文档之间的关系治理：分级 / 关联 / 替代 / 派生 / 影响 / 冲突。

密级规则：关系可见性取两端文档密级的最大值；任一端超出用户密级则整条不可见。
分级规则：hierarchy 的 target 为子文档，只允许一个父文档。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, ConflictError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service  # 引入 app.domain.services：审计服务

RELATION_TYPES = {"hierarchy", "reference", "supersedes", "derived", "impact", "conflict"}  # 设定 RELATION_TYPES：冲突检测、影响分析


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def list_relations(db: Session, *, document_id: int | None, max_clearance: int) -> list[dict]:  # 定义 list_relations：最高密级权限、文档归属
    where = [ # 设定 where：保存当前步骤处理结果
        "r.deleted_at IS NULL", "ds.deleted_at IS NULL", "dt.deleted_at IS NULL",  # 处理软删除时间
        "MAX(ds.classification, dt.classification) <= :mc",  # 设定 密级：密级
    ]
    params: dict = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    if document_id:  # 条件判定：文档归属，命中后进入对应处理分支
        where.append("(r.source_id=:d OR r.target_id=:d)")  # 设定 关系起点：关系终点
        params["d"] = document_id  # 设定 请求参数：文档归属
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT r.*, ds.title AS source_title, ds.doc_no AS source_doc_no, "  # 处理标题
        "ds.classification AS source_classification, dt.title AS target_title, "  # 处理密级、标题
        "dt.doc_no AS target_doc_no, dt.classification AS target_classification "  # 处理密级
        "FROM document_relation r "  # 处理文档关系表
        "JOIN document ds ON ds.id=r.source_id JOIN document dt ON dt.id=r.target_id "  # 设定 浏览器文档对象：关系起点、关系终点、浏览器文档对象
        f"WHERE {' AND '.join(where)} ORDER BY r.id" # 调用 join：执行对应业务步骤
    ), params).mappings().all()  # 执行调用：请求参数
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def add_relation(db: Session, *, source_id: int, target_id: int, relation_type: str,  # 定义 add_relation：关系起点、关系终点
                 note: str | None, user_id: int, user_name: str,  # 处理操作人名称、操作人标识
                 max_clearance: int) -> dict:  # 处理最高密级权限
    if relation_type not in RELATION_TYPES:  # 条件判定：relation_type not in RELATION_TYPES:，命中后进入对应处理分支
        raise BadRequestError("关系类型不合法")  # 抛出异常：BadRequestError("关系类型不合法")，中止当前流程并向上层传播
    if source_id == target_id:  # 条件判定：关系起点、关系终点，命中后进入对应处理分支
        raise BadRequestError("文档不能与自身建立关系")  # 抛出异常：BadRequestError("文档不能与自身建立关系")，中止当前流程并向上层传播
    docs = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT id,title,classification FROM document "  # 处理密级、浏览器文档对象、标题
        "WHERE id IN (:a,:b) AND deleted_at IS NULL"  # 处理软删除时间
    ), {"a": source_id, "b": target_id}).mappings().all()  # 执行调用：关系起点、关系终点
    if len(docs) != 2 or any(d["classification"] > max_clearance for d in docs):  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise NotFoundError("文档不存在或密级不足")  # 抛出异常：NotFoundError("文档不存在或密级不足")，中止当前流程并向上层传播
    if relation_type == "hierarchy":  # 条件判定：relation_type == "hierarchy":，命中后进入对应处理分支
        exists = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT 1 FROM document_relation WHERE target_id=:t AND relation_type='hierarchy' "  # 设定 文档关系表、关系终点：文档关系表、关系终点
            "AND deleted_at IS NULL"  # 处理软删除时间
        ), {"t": target_id}).first()  # 执行调用：关系终点
        if exists:  # 条件判定：exists:，命中后进入对应处理分支
            raise ConflictError("该文档已有父级，分级关系只允许单父")  # 抛出异常：ConflictError("该文档已有父级，分级关系只允许单父")，中止当前流程并向上层传播
    now = _now() # 调用 _now：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "INSERT INTO document_relation(source_id,target_id,relation_type,note,created_by,"  # 处理文档关系表、关系起点、关系终点
            "created_at,updated_at) VALUES(:s,:t,:r,:n,:u,:c,:u2)"  # 处理创建时间、更新时间
        ), {"s": source_id, "t": target_id, "r": relation_type, "n": note,  # 处理关系起点、关系终点
            "u": user_id, "c": now, "u2": now})  # 处理操作人标识
    except Exception as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        raise ConflictError("相同文档关系已存在") from exc  # 抛出异常：ConflictError("相同文档关系已存在") from exc，中止当前流程并向上层传播
    rid = db.execute(text("SELECT last_insert_rowid()")).scalar_one() # 调用 scalar_one：执行对应业务步骤
    audit_service.record(db, user_id, user_name, "document_relation_add", "document_relation",  # 记录审计：文档关系表、审计服务、操作人名称、操作人标识
                         resource_id=str(rid), after={"source": source_id, "target": target_id,  # 设定 resource_id：关系起点、关系终点
                                                      "type": relation_type, "note": note}, # 映射 type → relation_type, "note": note}，用于筛选与中文展示
                         clearance=max(d["classification"] for d in docs))  # 设定 密级权限：密级
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return {"id": int(rid), "sourceId": source_id, "targetId": target_id,  # 返回关系起点、关系终点，作为本步骤输出
            "relationType": relation_type, "note": note} # 映射 relationType → relation_type, "note": note，用于筛选与中文展示


def delete_relation(db: Session, *, relation_id: int, user_id: int, user_name: str,  # 定义 delete_relation：操作人名称、操作人标识
                    max_clearance: int) -> None:  # 处理最高密级权限
    row = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT r.*, MAX(ds.classification,dt.classification) AS clr "  # 处理密级
        "FROM document_relation r JOIN document ds ON ds.id=r.source_id "  # 设定 文档关系表、浏览器文档对象：关系起点
        "JOIN document dt ON dt.id=r.target_id WHERE r.id=:i AND r.deleted_at IS NULL"  # 设定 浏览器文档对象：软删除时间、关系终点
    ), {"i": relation_id}).mappings().first() # 调用 first：执行对应业务步骤
    if not row or row["clr"] > max_clearance:  # 条件判定：最高密级权限，命中后进入对应处理分支
        raise NotFoundError("文档关系不存在或密级不足")  # 抛出异常：NotFoundError("文档关系不存在或密级不足")，中止当前流程并向上层传播
    db.execute(text("UPDATE document_relation SET deleted_at=:t WHERE id=:i"),  # 写入数据库：文档关系表、软删除时间
               {"t": _now(), "i": relation_id}) # 调用 _now：执行对应业务步骤
    audit_service.record(db, user_id, user_name, "document_relation_delete", "document_relation",  # 记录审计：文档关系表、审计服务、操作人名称、操作人标识
                         resource_id=str(relation_id), before=dict(row), after={"deleted": True}, # 调用 dict：执行对应业务步骤
                         clearance=int(row["clr"]))  # 设定 密级权限：密级权限
    db.commit()  # 提交事务，使本次变更与审计记录原子落库

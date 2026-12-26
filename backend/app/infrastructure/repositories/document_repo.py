"""文档仓储：document / version / paragraph / profile / structure_node 数据访问。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


# ---------------- 幂等键 ----------------

def get_idempotency(db: Session, key: str) -> dict | None: # 调用 get_idempotency：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT idempotency_key, result_json FROM idempotency_store WHERE idempotency_key=:k"),  # 设定 幂等键：幂等键
        {"k": key}, # 按业务契约完成当前步骤处理
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def save_idempotency(db: Session, key: str, result: dict) -> None:  # 定义 save_idempotency：结果
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("INSERT OR IGNORE INTO idempotency_store(idempotency_key, result_json, created_at) "  # 处理幂等键、创建时间
             "VALUES (:k,:r,:c)"), # 调用 VALUES：执行对应业务步骤
        {"k": key, "r": json.dumps(result, ensure_ascii=False), "c": _now()},  # 设定 结果：结果
    )


# ---------------- document ----------------

def find_by_hash(db: Session, file_hash: str) -> dict | None: # 调用 find_by_hash：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM document WHERE file_hash=:h AND deleted_at IS NULL"),  # 设定 浏览器文档对象：软删除时间
        {"h": file_hash}, # 按业务契约完成当前步骤处理
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def create_document(db: Session, *, title: str, doc_no: str | None, revision_no: str | None,  # 定义 create_document：版本号、标题
                    issuing_org: str | None, language: str, classification: int,  # 处理密级
                    file_hash: str, source_path: str, fmt: str, page_count: int | None,  # 处理页数与落盘路径
                    effective_from: str | None = None, effective_to: str | None = None) -> dict: # 生效/失效日期，与画像同源
    now = _now() # 调用 _now：执行对应业务步骤
    # 已软删文档保留审计记录但释放唯一文件哈希（改为墓碑值），允许用户重新导入同一份条令
    db.execute(text(
        "UPDATE document SET file_hash='deleted:' || CAST(id AS TEXT) || ':' || file_hash "
        "WHERE file_hash=:h AND deleted_at IS NOT NULL AND file_hash NOT LIKE 'deleted:%'"
    ), {"h": file_hash})
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO document(title,doc_no,revision_no,issuing_org,language,classification,"  # 处理密级、版本号、浏览器文档对象、标题
            "effective_from,effective_to,file_hash,source_path,fmt,page_count,created_at,updated_at) "  # 写入生效/失效日期与落盘信息
            "VALUES(:t,:dn,:rn,:io,:lang,:cl,:ef,:et,:fh,:sp,:fmt,:pc,:ca,:ua)" # 调用 VALUES：执行对应业务步骤
        ),
        {"t": title, "dn": doc_no, "rn": revision_no, "io": issuing_org, "lang": language,  # 处理版本号、标题
         "cl": classification, "ef": effective_from, "et": effective_to,  # 回填自动抽取的生效/失效日期
         "fh": file_hash, "sp": source_path, "fmt": fmt,  # 处理密级
         "pc": page_count, "ca": now, "ua": now}, # 映射 pc → page_count, "ca": now, "ua": now}，用于筛选与中文展示
    )
    return {"id": r.lastrowid} # 返回当前计算或渲染结果


def create_version(db: Session, document_id: int, version_no: int, version_type: str,  # 定义 create_version：文档归属
                   language: str, file_hash: str, page_count: int | None) -> dict: # 字段 language，定义数据结构契约
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO document_version(document_id,version_no,version_type,language,file_hash,"  # 处理文档版本表、文档归属
            "page_count,created_at) VALUES(:d,:vn,:vt,:lang,:fh,:pc,:ca)"  # 处理创建时间
        ),
        {"d": document_id, "vn": version_no, "vt": version_type, "lang": language,  # 处理文档归属
         "fh": file_hash, "pc": page_count, "ca": _now()}, # 映射 fh → file_hash, "pc": page_count, "ca": _now()}，用于筛选与中文展示
    )
    return {"id": r.lastrowid} # 返回当前计算或渲染结果


_LATEST_VERSION = ( # 定义模块级常量 _LATEST_VERSION，约束处理边界
    "(SELECT id FROM document_version dv WHERE dv.document_id=document.id "  # 设定 文档版本表、文档归属：浏览器文档对象
    "ORDER BY dv.version_no DESC, dv.id DESC LIMIT 1) AS version_id"  # 处理版本归属
)


def list_documents(db: Session, max_clearance: int, limit: int, offset: int,  # 定义 list_documents：最高密级权限、偏移量、分页上限
                   q: str | None = None) -> tuple[list[dict], int]: # 接口入参 q，由调用方按契约传入
    where = "deleted_at IS NULL AND classification <= :mc"  # 设定 where：密级、软删除时间
    params: dict[str, object] = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    if q:  # 条件判定：q:，命中后进入对应处理分支
        where += " AND (title LIKE :q OR doc_no LIKE :q)"  # 设定 where +：标题
        params["q"] = f"%{q}%"  # 设定 请求参数：请求参数
    total = db.execute(  # 设定 总条数：总条数
        text(f"SELECT COUNT(*) FROM document WHERE {where}"), params  # 处理浏览器文档对象、请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            f"SELECT document.*, {_LATEST_VERSION}, "  # 处理浏览器文档对象
            "(SELECT p.profile_status FROM doctrine_profile p JOIN document_version dv ON dv.id=p.version_id "  # 画像状态子查询，供列表直接显示
            "WHERE dv.document_id=document.id ORDER BY dv.version_no DESC, dv.id DESC LIMIT 1) AS profile_status, "  # 取最新版本画像
            "(SELECT COUNT(*) FROM translation t WHERE t.document_id=document.id) AS translation_count "  # 设定 文档归属、译文：浏览器文档对象
            f"FROM document WHERE {where} "  # 处理浏览器文档对象
            "ORDER BY document.id DESC LIMIT :lim OFFSET :off"  # 处理浏览器文档对象
        ),
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出


def get_document(db: Session, doc_id: int, max_clearance: int) -> dict | None:  # 定义 get_document：最高密级权限
    row = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT *, {_LATEST_VERSION}, " # 调用 text：执行对应业务步骤
             "(SELECT COUNT(*) FROM translation t WHERE t.document_id=document.id) AS translation_count "  # 设定 文档归属、译文：浏览器文档对象
             "FROM document "  # 处理浏览器文档对象
             "WHERE id=:id AND deleted_at IS NULL AND classification <= :mc"),  # 设定 "WHERE id：密级、软删除时间
        {"id": doc_id, "mc": max_clearance},  # 处理最高密级权限
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def get_version(db: Session, version_id: int) -> dict | None:  # 定义 get_version：版本归属
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM document_version WHERE id=:id"), {"id": version_id}  # 设定 文档版本表：版本归属
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def soft_delete(db: Session, doc_id: int) -> bool: # 调用 soft_delete：执行对应业务步骤
    """软删文档：写 deleted_at，并同步标删该版本下的实例与规定。

    版本/段落/证据原文保留以便审计追溯，但所有知识资产视图统一按
    deleted_at IS NULL 过滤，避免用户看到「已删除条令」的孤儿实例。
    """
    now = _now() # 调用 _now：执行对应业务步骤
    r = db.execute( # 调用 execute：执行数据库语句
        text("UPDATE document SET deleted_at=:now, updated_at=:now "  # 设定 软删除时间、浏览器文档对象：更新时间
             "WHERE id=:id AND deleted_at IS NULL"),  # 设定 "WHERE id：软删除时间
        {"id": doc_id, "now": now}, # 按业务契约完成当前步骤处理
    )
    if r.rowcount > 0:  # 条件判定：r.rowcount > 0:，命中后进入对应处理分支
        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "UPDATE document_relation SET deleted_at=:now WHERE deleted_at IS NULL "  # 设定 文档关系表、软删除时间：软删除时间
            "AND (source_id=:id OR target_id=:id)"), {"id": doc_id, "now": now})  # 设定 关系起点：关系终点
        # M44：级联标删知识实例与规定级条目，保证图谱/视图/统计/验收口径一致（软删可恢复）
        db.execute(text(
            "UPDATE instance SET deleted_at=:now, updated_at=:now "
            "WHERE deleted_at IS NULL AND version_id IN "
            "(SELECT id FROM document_version WHERE document_id=:id)"), {"id": doc_id, "now": now})
        db.execute(text(
            "UPDATE doctrine_statement SET deleted_at=:now, updated_at=:now "
            "WHERE deleted_at IS NULL AND document_id=:id"), {"id": doc_id, "now": now})
    return r.rowcount > 0 # 返回当前计算或渲染结果


def count_impact(db: Session, doc_id: int) -> dict: # 调用 count_impact：执行对应业务步骤
    """统计文档删除影响面：版本/段落/实例/证据数量，供前端提示。"""
    versions = [r[0] for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM document_version WHERE document_id=:d"), {"d": doc_id}  # 设定 文档版本表、文档归属：文档版本表、文档归属
    ).fetchall()] # 调用 fetchall：执行对应业务步骤
    relations = db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM document_relation WHERE deleted_at IS NULL "  # 处理文档关系表、软删除时间
             "AND (source_id=:d OR target_id=:d)"), {"d": doc_id}  # 设定 关系起点：关系终点
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    if not versions:  # 条件判定：not versions:，命中后进入对应处理分支
        return {"versions": 0, "paragraphs": 0, "instances": 0, # 返回当前计算或渲染结果
                "evidence": 0, "relatedDocs": int(relations)}  # 处理证据锚点
    ph = ",".join(f":v{i}" for i in range(len(versions))) # 调用 len：获取集合长度
    params = {f"v{i}": v for i, v in enumerate(versions)}  # 设定 请求参数：请求参数
    paragraphs = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT COUNT(*) FROM paragraph WHERE version_id IN ({ph})"), params  # 处理版本归属、请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    instances = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT COUNT(*) FROM instance WHERE version_id IN ({ph}) AND deleted_at IS NULL"), params  # 处理版本归属、软删除时间、知识实例、请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    evidence = db.execute(  # 设定 证据锚点：证据锚点
        text(f"SELECT COUNT(*) FROM evidence e JOIN paragraph p ON e.paragraph_id=p.id "  # 设定 证据锚点：证据锚点
             f"WHERE p.version_id IN ({ph})"), params  # 处理版本归属、请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    return {"versions": len(versions), "paragraphs": paragraphs, # 调用 len：获取集合长度
            "instances": instances, "evidence": evidence, "relatedDocs": int(relations)}  # 处理证据锚点


# ---------------- paragraph / structure ----------------

def replace_paragraphs(db: Session, version_id: int, paragraphs: list[dict]) -> None:  # 定义 replace_paragraphs：版本归属
    db.execute(text("DELETE FROM paragraph WHERE version_id=:v"), {"v": version_id})  # 写入数据库：版本归属
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("DELETE FROM document_structure_node WHERE version_id=:v"), {"v": version_id}  # 接收版本归属入参，供本步骤按该维度处理
    )
    now = _now() # 调用 _now：执行对应业务步骤
    for p in paragraphs:  # 遍历处理：p in paragraphs:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text(  # 处理text(
                "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,"  # 处理文档归属、版本归属、字符起始偏移
                "char_end,created_at,updated_at) "  # 处理创建时间、更新时间、字符结束偏移
                "VALUES(:d,:v,:pi,:pn,:tx,:cs,:ce,:ca,:ua)" # 调用 VALUES：执行对应业务步骤
            ),
            {"d": p["document_id"], "v": version_id, "pi": p["para_index"],  # 处理文档归属、版本归属
             "pn": p["page_no"], "tx": p["text"], "cs": p["char_start"],  # 处理字符起始偏移
             "ce": p["char_end"], "ca": now, "ua": now},  # 处理字符结束偏移
        )
    # 结构树根：每页一个 section 节点
    pages = sorted({p["page_no"] for p in paragraphs})
    for i, page in enumerate(pages):  # 遍历处理：页码，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text(  # 处理text(
                "INSERT INTO document_structure_node(version_id,parent_id,node_type,title,page_no,"  # 处理版本归属、标题
                "sort_order,created_at) VALUES(:v,NULL,'section',:t,:pn,:so,:ca)"  # 处理创建时间
            ),
            {"v": version_id, "t": f"第 {page} 页", "pn": page, "so": i, "ca": now},  # 处理版本归属、页码
        )


def count_paragraphs(db: Session, version_id: int) -> tuple[int, int]:  # 定义 count_paragraphs：版本归属
    pc = db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM paragraph WHERE version_id=:v"), {"v": version_id}  # 接收版本归属入参，供本步骤按该维度处理
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    sc = db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM document_structure_node WHERE version_id=:v"),  # 设定 版本归属：版本归属
        {"v": version_id},  # 处理版本归属
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    return pc, sc # 返回当前计算或渲染结果


def list_paragraphs(db: Session, version_id: int, page_no: int | None, limit: int, offset: int) -> tuple[list[dict], int]:  # 定义 list_paragraphs：版本归属、偏移量、分页上限
    where = "version_id=:v"  # 设定 where：版本归属
    params: dict[str, Any] = {"v": version_id}  # 设定 请求参数：版本归属
    if page_no is not None:  # 条件判定：page_no is not None:，命中后进入对应处理分支
        where += " AND page_no=:pn" # 传入 where + 参数
        params["pn"] = page_no  # 设定 请求参数：请求参数
    total = db.execute(text(f"SELECT COUNT(*) FROM paragraph WHERE {where}"), params).scalar_one()  # 设定 总条数：请求参数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM paragraph WHERE {where} ORDER BY para_index LIMIT :lim OFFSET :off"), # 调用 text：执行对应业务步骤
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出


# ---------------- profile ----------------

def get_profile(db: Session, version_id: int) -> dict | None:  # 定义 get_profile：版本归属
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM doctrine_profile WHERE version_id=:v"), {"v": version_id}  # 接收版本归属入参，供本步骤按该维度处理
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def upsert_profile(db: Session, version_id: int, data: dict, confirm: bool, user_id: int) -> dict:  # 定义 upsert_profile：版本归属、操作人标识
    existing = get_profile(db, version_id)  # 设定 existing：版本归属
    status = "confirmed" if confirm else "draft"  # 设定 状态：草稿
    now = _now() # 调用 _now：执行对应业务步骤
    fields = { # 设定 fields：保存当前步骤处理结果
        "doc_no": data.get("doc_no"), # 映射 doc_no → data.get("doc_no")，用于筛选与中文展示
    }
    # 简化：用显式字段映射
    payload = {
        "v": version_id,  # 处理版本归属
        "dn": data.get("doc_no"), # 映射 dn → data.get("doc_no")，用于筛选与中文展示
        "rn": data.get("revision_no"),  # 处理版本号
        "io": data.get("issuing_org"), # 映射 io → data.get("issuing_org")，用于筛选与中文展示
        "ef": data.get("effective_from"), # 映射 ef → data.get("effective_from")，用于筛选与中文展示
        "et": data.get("effective_to"), # 映射 et → data.get("effective_to")，用于筛选与中文展示
        "dt": json.dumps(data.get("domain_tags", []), ensure_ascii=False), # 映射 dt → json.dumps(data.get("domain_tags", []), ensure_ascii=False)，用于筛选与中文展示
        "bt": json.dumps(data.get("business_types", []), ensure_ascii=False), # 映射 bt → json.dumps(data.get("business_types", []), ensure_ascii=False)，用于筛选与中文展示
        "lt": json.dumps(data.get("level_tags", []), ensure_ascii=False), # 映射 lt → json.dumps(data.get("level_tags", []), ensure_ascii=False)，用于筛选与中文展示
        "cl": data["classification"],  # 处理密级
        "st": status,  # 处理状态
        "cb": user_id if confirm else None,  # 处理操作人标识
        "ct": now if confirm else None, # 映射 ct → now if confirm else None，用于筛选与中文展示
        "ua": now, # 映射 ua → now，用于筛选与中文展示
    }
    if existing:  # 条件判定：existing:，命中后进入对应处理分支
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text(  # 处理text(
                "UPDATE doctrine_profile SET doc_no=:dn, revision_no=:rn, issuing_org=:io," # 传入或设定 对应字段：版本号
                "effective_from=:ef, effective_to=:et, domain_tags_json=:dt," # 传入 "effective_from 参数
                "business_types_json=:bt, level_tags_json=:lt, classification=:cl," # 传入或设定 对应字段：密级
                "profile_status=:st, confirmed_by=:cb, confirmed_at=:ct, updated_at=:ua "  # 设定 "profile_status：更新时间
                "WHERE version_id=:v"  # 设定 版本归属：版本归属
            ),
            payload,  # 处理结构化载荷
        )
    else:  # 兜底分支：上述条件均未命中时执行
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text(  # 处理text(
                "INSERT INTO doctrine_profile(version_id,doc_no,revision_no,issuing_org,"  # 处理版本号、版本归属
                "effective_from,effective_to,domain_tags_json,business_types_json,level_tags_json," # 按业务契约完成当前步骤处理
                "classification,profile_status,confirmed_by,confirmed_at,created_at,updated_at) "  # 处理密级、创建时间、更新时间
                "VALUES(:v,:dn,:rn,:io,:ef,:et,:dt,:bt,:lt,:cl,:st,:cb,:ct,:ua,:ua)" # 调用 VALUES：执行对应业务步骤
            ),
            payload,  # 处理结构化载荷
        )
    return get_profile(db, version_id)  # type: ignore[return-value]

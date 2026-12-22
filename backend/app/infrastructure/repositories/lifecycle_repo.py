"""生命周期仓储：knowledge_lifecycle + conflict_report 数据访问。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def upsert(db: Session, *, target_type: str, target_id: int, status: str,  # 定义 upsert：关系终点、状态
           relation_type: str | None = None, related_id: int | None = None, # 接口入参 relation_type，由调用方按契约传入
           effective_from: str | None = None, effective_to: str | None = None, # 接口入参 effective_from，由调用方按契约传入
           published_at: str | None = None, reviewer_id: int | None = None, # 接口入参 published_at，由调用方按契约传入
           meta: dict | None = None) -> dict: # 接口入参 meta，由调用方按契约传入
    """upsert by (target_type,target_id)；published_at 非 None 时才覆盖写入。"""
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text(  # 处理text(
            "INSERT INTO knowledge_lifecycle(target_type,target_id,knowledge_status,"  # 处理关系终点
            "relation_type,related_id,effective_from,effective_to,published_at,reviewer_id,"  # 处理复核人标识
            "meta_json,created_at,updated_at) "  # 处理创建时间、更新时间
            "VALUES(:tt,:ti,:ks,:rt,:ri,:ef,:et,:pa,:rv,:mj,datetime('now'),datetime('now')) " # 调用 datetime：执行对应业务步骤
            "ON CONFLICT(target_type,target_id) DO UPDATE SET "  # 处理关系终点
            "knowledge_status=excluded.knowledge_status," # 传入或设定 对应字段：按业务契约赋值
            "relation_type=COALESCE(excluded.relation_type,knowledge_lifecycle.relation_type)," # 调用 COALESCE：执行对应业务步骤
            "related_id=COALESCE(excluded.related_id,knowledge_lifecycle.related_id)," # 调用 COALESCE：执行对应业务步骤
            "effective_from=COALESCE(excluded.effective_from,knowledge_lifecycle.effective_from)," # 调用 COALESCE：执行对应业务步骤
            "effective_to=COALESCE(excluded.effective_to,knowledge_lifecycle.effective_to)," # 调用 COALESCE：执行对应业务步骤
            "published_at=COALESCE(excluded.published_at,knowledge_lifecycle.published_at)," # 调用 COALESCE：执行对应业务步骤
            "reviewer_id=COALESCE(excluded.reviewer_id,knowledge_lifecycle.reviewer_id),"  # 接收复核人标识入参，供本步骤按该维度处理
            "meta_json=excluded.meta_json, updated_at=datetime('now')"  # 设定 "meta_json：更新时间
        ),
        {
            "tt": target_type, "ti": target_id, "ks": status,  # 处理关系终点、状态
            "rt": relation_type, "ri": related_id, # 映射 rt → relation_type, "ri": related_id，用于筛选与中文展示
            "ef": effective_from, "et": effective_to, "pa": published_at, # 映射 ef → effective_from, "et": effective_to, "pa": published_at，用于筛选与中文展示
            "rv": reviewer_id, "mj": json.dumps(meta or {}, ensure_ascii=False),  # 设定 复核人标识：复核人标识
        },
    )
    return get(db, target_type, target_id)  # type: ignore[return-value]


def get(db: Session, target_type: str, target_id: int) -> dict | None:  # 定义 get：关系终点
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM knowledge_lifecycle WHERE target_type=:tt AND target_id=:ti"), # 传入或设定 对应字段：关系终点
        {"tt": target_type, "ti": target_id},  # 处理关系终点
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


# ---------------- conflict_report ----------------

def list_conflicts(db: Session, status: str | None, max_clearance: int,  # 定义 list_conflicts：最高密级权限、状态
                   limit: int, offset: int) -> tuple[list[dict], int]:  # 处理偏移量、分页上限
    where = "classification <= :mc"  # 设定 where：密级
    params: dict[str, Any] = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    if status:  # 条件判定：状态，命中后进入对应处理分支
        where += " AND status=:st"  # 设定 where +：状态
        params["st"] = status  # 设定 请求参数：状态
    total = db.execute(  # 设定 总条数：总条数
        text(f"SELECT COUNT(*) FROM conflict_report WHERE {where}"), params  # 处理请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM conflict_report WHERE {where} ORDER BY id DESC LIMIT :lim OFFSET :off"), # 调用 text：执行对应业务步骤
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出


def insert_conflict(db: Session, *, conflict_type: str, subject: str, # 调用 insert_conflict：执行对应业务步骤
                    source_a: str | None, source_b: str | None, difference: str | None, # 字段 source_a，定义数据结构契约
                    suggestion: str | None, classification: int) -> int:  # 处理密级
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO conflict_report(conflict_type,subject,source_a,source_b,difference," # 调用 conflict_report：执行对应业务步骤
            "suggestion,classification,status,created_at,updated_at) "  # 处理密级、创建时间、更新时间、状态
            "VALUES(:ct,:sj,:sa,:sb,:df,:sg,:cl,'open',datetime('now'),datetime('now'))" # 调用 datetime：执行对应业务步骤
        ),
        {"ct": conflict_type, "sj": subject, "sa": source_a, "sb": source_b, # 按业务契约完成当前步骤处理
         "df": difference, "sg": suggestion, "cl": classification},  # 处理密级
    )
    return r.lastrowid  # type: ignore[return-value]


def decide_conflict(db: Session, conflict_id: int, decision: str, decided_by: int) -> dict | None: # 调用 decide_conflict：执行对应业务步骤
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text(  # 处理text(
            "UPDATE conflict_report SET status=:st, decision=:d, decided_by=:db, "  # 设定 状态：状态
            "updated_at=datetime('now') WHERE id=:id"  # 设定 更新时间：更新时间
        ),
        {"st": "resolved" if decision == "resolved" else "dismissed", # 传入或设定 对应字段：按业务契约赋值
         "d": decision, "db": decided_by, "id": conflict_id}, # 映射 d → decision, "db": decided_by, "id": conflict_id}，用于筛选与中文展示
    )
    return get_conflict(db, conflict_id) # 调用 get_conflict：执行对应业务步骤


def get_conflict(db: Session, conflict_id: int) -> dict | None: # 调用 get_conflict：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM conflict_report WHERE id=:id"), {"id": conflict_id} # 调用 text：执行对应业务步骤
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤

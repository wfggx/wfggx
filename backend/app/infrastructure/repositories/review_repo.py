"""复核仓储：review_queue / review_decision / conflict_report 数据访问。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


# ---------------- review_queue ----------------

def upsert_queue(db: Session, *, target_type: str, target_id: int,  # 定义 upsert_queue：关系终点
                 classification: int, priority: int = 0) -> int:  # 设定 密级：密级
    """幂等入队（UNIQUE(target_type,target_id)）。返回队列 ID。"""
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text(  # 处理text(
            "INSERT INTO review_queue(target_type,target_id,priority,status,classification,created_at) "  # 处理密级、创建时间、关系终点、状态
            "VALUES(:tt,:ti,:pr,'pending',:cl,:ca) " # 调用 VALUES：执行对应业务步骤
            "ON CONFLICT(target_type,target_id) DO NOTHING"  # 处理关系终点
        ),
        {"tt": target_type, "ti": target_id, "pr": priority,  # 处理关系终点
         "cl": classification, "ca": _now()},  # 处理密级
    )
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM review_queue WHERE target_type=:tt AND target_id=:ti"), # 传入或设定 对应字段：关系终点
        {"tt": target_type, "ti": target_id},  # 处理关系终点
    ).first() # 调用 first：执行对应业务步骤
    return int(row[0]) # 调用 int：转换为整数


def list_queue(db: Session, status: str | None, max_clearance: int,  # 定义 list_queue：最高密级权限、状态
               limit: int, offset: int) -> tuple[list[dict], int]:  # 处理偏移量、分页上限
    where = "classification <= :mc"  # 设定 where：密级
    params: dict[str, Any] = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    if status:  # 条件判定：状态，命中后进入对应处理分支
        where += " AND status=:st"  # 设定 where +：状态
        params["st"] = status  # 设定 请求参数：状态
    total = db.execute(  # 设定 总条数：总条数
        text(f"SELECT COUNT(*) FROM review_queue WHERE {where}"), params  # 处理请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM review_queue WHERE {where} " # 调用 text：执行对应业务步骤
             f"ORDER BY priority DESC, id ASC LIMIT :lim OFFSET :off"), # 按业务契约完成当前步骤处理
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出


def get_queue(db: Session, queue_id: int) -> dict | None: # 调用 get_queue：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM review_queue WHERE id=:id"), {"id": queue_id} # 调用 text：执行对应业务步骤
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def get_queue_by_target(db: Session, target_type: str, target_id: int) -> dict | None:  # 定义 get_queue_by_target：关系终点
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM review_queue WHERE target_type=:tt AND target_id=:ti"), # 传入或设定 对应字段：关系终点
        {"tt": target_type, "ti": target_id},  # 处理关系终点
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def mark_queue(db: Session, queue_id: int, status: str, claim_by: int | None = None) -> None:  # 定义 mark_queue：状态
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE review_queue SET status=:st, claim_by=:cb WHERE id=:id"),  # 设定 状态：状态
        {"st": status, "cb": claim_by, "id": queue_id},  # 处理状态
    )


def insert_decision(db: Session, *, queue_id: int | None, target_type: str, target_id: int,  # 定义 insert_decision：关系终点
                    decision: str, reviewer_id: int, note: str | None,  # 处理复核人标识
                    before: dict | None, after: dict | None) -> int: # 字段 before，定义数据结构契约
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO review_decision(queue_id,target_type,target_id,decision,reviewer_id,"  # 处理复核人标识、关系终点
            "note,before_json,after_json,created_at) "  # 处理创建时间
            "VALUES(:q,:tt,:ti,:d,:rid,:n,:bj,:aj,datetime('now'))" # 调用 datetime：执行对应业务步骤
        ),
        {
            "q": queue_id, "tt": target_type, "ti": target_id, "d": decision,  # 处理关系终点
            "rid": reviewer_id, "n": note,  # 处理复核人标识
            "bj": json.dumps(before, ensure_ascii=False) if before else None, # 映射 bj → json.dumps(before, ensure_ascii=False) if before else None，用于筛选与中文展示
            "aj": json.dumps(after, ensure_ascii=False) if after else None, # 映射 aj → json.dumps(after, ensure_ascii=False) if after else None，用于筛选与中文展示
        },
    )
    return r.lastrowid  # type: ignore[return-value]

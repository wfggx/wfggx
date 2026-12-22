"""运维仓储：审计查询 / 指标统计快照 / 备份清单。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def audit_query(db: Session, *, max_clearance: int, page: int, limit: int,  # 定义 audit_query：最高密级权限、分页上限、页码
                actor: str | None = None, action: str | None = None,  # 设定 操作主体：动作要素
                resource_type: str | None = None, # 接口入参 resource_type，由调用方按契约传入
                date_from: str | None = None, date_to: str | None = None) -> dict: # 接口入参 date_from，由调用方按契约传入
    where = ["(clearance IS NULL OR clearance <= :mc)"]  # 设定 where：密级权限
    params: dict[str, Any] = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    if actor:  # 条件判定：操作主体，命中后进入对应处理分支
        where.append("actor_name LIKE :actor"); params["actor"] = f"%{actor}%"  # 设定 请求参数、操作主体：操作主体
    if action:  # 条件判定：动作要素，命中后进入对应处理分支
        where.append("action = :action"); params["action"] = action  # 设定 动作要素：请求参数、动作要素
    if resource_type:  # 条件判定：resource_type:，命中后进入对应处理分支
        where.append("resource_type = :rt"); params["rt"] = resource_type # 传入或设定 对应字段：请求参数
    if date_from:  # 条件判定：date_from:，命中后进入对应处理分支
        where.append("created_at >= :df"); params["df"] = date_from  # 设定 创建时间：请求参数
    if date_to:  # 条件判定：date_to:，命中后进入对应处理分支
        # 裸日期（YYYY-MM-DD）补全到当天 23:59:59.999999，避免漏掉整天记录
        dt = date_to if len(date_to) > 10 else date_to + "T23:59:59.999999"
        where.append("created_at <= :dt"); params["dt"] = dt  # 设定 创建时间：请求参数
    wsql = " AND ".join(where) # 调用 join：执行对应业务步骤
    total = db.execute(text(f"SELECT COUNT(*) FROM audit_log WHERE {wsql}"), params).scalar_one()  # 记录审计：审计日志表、请求参数、总条数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM audit_log WHERE {wsql} ORDER BY id DESC LIMIT :lim OFFSET :off"),  # 记录审计：审计日志表
        {**params, "lim": limit, "off": (page - 1) * limit},  # 处理请求参数、分页上限、页码
    ).mappings().all() # 调用 all：执行对应业务步骤
    items = []  # 设定 数据条目：数据条目
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        items.append({  # 处理数据条目
            "id": d["id"], "actorName": d["actor_name"], "action": d["action"],  # 处理动作要素
            "resourceType": d["resource_type"], "resourceId": d["resource_id"], # 映射 resourceType → d["resource_type"], "resourceId": d["resource_id"]，用于筛选与中文展示
            "clearance": d["clearance"], "ip": d["ip"], "createdAt": d["created_at"],  # 处理创建时间、密级权限
            "before": _maybe_json(d.get("before_json")), # 映射 before → _maybe_json(d.get("before_json"))，用于筛选与中文展示
            "after": _maybe_json(d.get("after_json")), # 映射 after → _maybe_json(d.get("after_json"))，用于筛选与中文展示
        })
    return {"items": items, "total": total, "page": page, "limit": limit}  # 返回数据条目、总条数、分页上限，作为本步骤输出


def _maybe_json(raw: str | None) -> Any: # 调用 _maybe_json：执行对应业务步骤
    if not raw:  # 条件判定：not raw:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return json.loads(raw) # 调用 loads：解析 JSON 文本为对象
    except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return raw # 返回当前计算或渲染结果


def save_snapshot(db: Session, scope: str, stats: dict) -> int: # 调用 save_snapshot：执行对应业务步骤
    r = db.execute( # 调用 execute：执行数据库语句
        text("INSERT INTO kb_stat_snapshot(scope,stats_json,created_at) VALUES(:s,:j,:c)"),  # 处理创建时间
        {"s": scope, "j": json.dumps(stats, ensure_ascii=False), "c": _now()}, # 调用 _now：执行对应业务步骤
    )
    return int(r.lastrowid) # 调用 int：转换为整数


def list_snapshots(db: Session, scope: str | None, limit: int) -> list[dict]:  # 定义 list_snapshots：分页上限
    where, params = "1=1", {}  # 设定 请求参数：请求参数
    if scope:  # 条件判定：scope:，命中后进入对应处理分支
        where += " AND scope=:s"; params["s"] = scope  # 设定 where +：请求参数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM kb_stat_snapshot WHERE {where} ORDER BY id DESC LIMIT :l"), # 调用 text：执行对应业务步骤
        {**params, "l": limit},  # 处理请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [{ # 返回当前计算或渲染结果
        "id": r["id"], "scope": r["scope"], # 映射 id → r["id"], "scope": r["scope"]，用于筛选与中文展示
        "stats": _maybe_json(r["stats_json"]), "createdAt": r["created_at"],  # 处理创建时间
    } for r in rows] # 按业务契约完成当前步骤处理

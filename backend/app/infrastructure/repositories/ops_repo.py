"""运维仓储：审计查询 / 指标统计快照 / 备份清单。"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def audit_query(db: Session, *, max_clearance: int, page: int, limit: int,
                actor: str | None = None, action: str | None = None,
                resource_type: str | None = None,
                date_from: str | None = None, date_to: str | None = None) -> dict:
    where = ["(clearance IS NULL OR clearance <= :mc)"]
    params: dict[str, Any] = {"mc": max_clearance}
    if actor:
        where.append("actor_name LIKE :actor"); params["actor"] = f"%{actor}%"
    if action:
        where.append("action = :action"); params["action"] = action
    if resource_type:
        where.append("resource_type = :rt"); params["rt"] = resource_type
    if date_from:
        where.append("created_at >= :df"); params["df"] = date_from
    if date_to:
        # 裸日期（YYYY-MM-DD）补全到当天 23:59:59.999999，避免漏掉整天记录
        dt = date_to if len(date_to) > 10 else date_to + "T23:59:59.999999"
        where.append("created_at <= :dt"); params["dt"] = dt
    wsql = " AND ".join(where)
    total = db.execute(text(f"SELECT COUNT(*) FROM audit_log WHERE {wsql}"), params).scalar_one()
    rows = db.execute(
        text(f"SELECT * FROM audit_log WHERE {wsql} ORDER BY id DESC LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": (page - 1) * limit},
    ).mappings().all()
    items = []
    for r in rows:
        d = dict(r)
        items.append({
            "id": d["id"], "actorName": d["actor_name"], "action": d["action"],
            "resourceType": d["resource_type"], "resourceId": d["resource_id"],
            "clearance": d["clearance"], "ip": d["ip"], "createdAt": d["created_at"],
            "before": _maybe_json(d.get("before_json")),
            "after": _maybe_json(d.get("after_json")),
        })
    return {"items": items, "total": total, "page": page, "limit": limit}


def _maybe_json(raw: str | None) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return raw


def save_snapshot(db: Session, scope: str, stats: dict) -> int:
    r = db.execute(
        text("INSERT INTO kb_stat_snapshot(scope,stats_json,created_at) VALUES(:s,:j,:c)"),
        {"s": scope, "j": json.dumps(stats, ensure_ascii=False), "c": _now()},
    )
    return int(r.lastrowid)


def list_snapshots(db: Session, scope: str | None, limit: int) -> list[dict]:
    where, params = "1=1", {}
    if scope:
        where += " AND scope=:s"; params["s"] = scope
    rows = db.execute(
        text(f"SELECT * FROM kb_stat_snapshot WHERE {where} ORDER BY id DESC LIMIT :l"),
        {**params, "l": limit},
    ).mappings().all()
    return [{
        "id": r["id"], "scope": r["scope"],
        "stats": _maybe_json(r["stats_json"]), "createdAt": r["created_at"],
    } for r in rows]

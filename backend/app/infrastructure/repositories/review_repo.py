"""复核仓储：review_queue / review_decision / conflict_report 数据访问。"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------- review_queue ----------------

def upsert_queue(db: Session, *, target_type: str, target_id: int,
                 classification: int, priority: int = 0) -> int:
    """幂等入队（UNIQUE(target_type,target_id)）。返回队列 ID。"""
    db.execute(
        text(
            "INSERT INTO review_queue(target_type,target_id,priority,status,classification,created_at) "
            "VALUES(:tt,:ti,:pr,'pending',:cl,:ca) "
            "ON CONFLICT(target_type,target_id) DO NOTHING"
        ),
        {"tt": target_type, "ti": target_id, "pr": priority,
         "cl": classification, "ca": _now()},
    )
    row = db.execute(
        text("SELECT id FROM review_queue WHERE target_type=:tt AND target_id=:ti"),
        {"tt": target_type, "ti": target_id},
    ).first()
    return int(row[0])


def list_queue(db: Session, status: str | None, max_clearance: int,
               limit: int, offset: int) -> tuple[list[dict], int]:
    where = "classification <= :mc"
    params: dict[str, Any] = {"mc": max_clearance}
    if status:
        where += " AND status=:st"
        params["st"] = status
    total = db.execute(
        text(f"SELECT COUNT(*) FROM review_queue WHERE {where}"), params
    ).scalar_one()
    rows = db.execute(
        text(f"SELECT * FROM review_queue WHERE {where} "
             f"ORDER BY priority DESC, id ASC LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total


def get_queue(db: Session, queue_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM review_queue WHERE id=:id"), {"id": queue_id}
    ).mappings().first()
    return dict(row) if row else None


def get_queue_by_target(db: Session, target_type: str, target_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM review_queue WHERE target_type=:tt AND target_id=:ti"),
        {"tt": target_type, "ti": target_id},
    ).mappings().first()
    return dict(row) if row else None


def mark_queue(db: Session, queue_id: int, status: str, claim_by: int | None = None) -> None:
    db.execute(
        text("UPDATE review_queue SET status=:st, claim_by=:cb WHERE id=:id"),
        {"st": status, "cb": claim_by, "id": queue_id},
    )


def insert_decision(db: Session, *, queue_id: int | None, target_type: str, target_id: int,
                    decision: str, reviewer_id: int, note: str | None,
                    before: dict | None, after: dict | None) -> int:
    r = db.execute(
        text(
            "INSERT INTO review_decision(queue_id,target_type,target_id,decision,reviewer_id,"
            "note,before_json,after_json,created_at) "
            "VALUES(:q,:tt,:ti,:d,:rid,:n,:bj,:aj,datetime('now'))"
        ),
        {
            "q": queue_id, "tt": target_type, "ti": target_id, "d": decision,
            "rid": reviewer_id, "n": note,
            "bj": json.dumps(before, ensure_ascii=False) if before else None,
            "aj": json.dumps(after, ensure_ascii=False) if after else None,
        },
    )
    return r.lastrowid  # type: ignore[return-value]

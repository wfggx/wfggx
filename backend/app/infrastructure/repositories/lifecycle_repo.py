"""生命周期仓储：knowledge_lifecycle + conflict_report 数据访问。"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def upsert(db: Session, *, target_type: str, target_id: int, status: str,
           relation_type: str | None = None, related_id: int | None = None,
           effective_from: str | None = None, effective_to: str | None = None,
           published_at: str | None = None, reviewer_id: int | None = None,
           meta: dict | None = None) -> dict:
    """upsert by (target_type,target_id)；published_at 非 None 时才覆盖写入。"""
    db.execute(
        text(
            "INSERT INTO knowledge_lifecycle(target_type,target_id,knowledge_status,"
            "relation_type,related_id,effective_from,effective_to,published_at,reviewer_id,"
            "meta_json,created_at,updated_at) "
            "VALUES(:tt,:ti,:ks,:rt,:ri,:ef,:et,:pa,:rv,:mj,datetime('now'),datetime('now')) "
            "ON CONFLICT(target_type,target_id) DO UPDATE SET "
            "knowledge_status=excluded.knowledge_status,"
            "relation_type=COALESCE(excluded.relation_type,knowledge_lifecycle.relation_type),"
            "related_id=COALESCE(excluded.related_id,knowledge_lifecycle.related_id),"
            "effective_from=COALESCE(excluded.effective_from,knowledge_lifecycle.effective_from),"
            "effective_to=COALESCE(excluded.effective_to,knowledge_lifecycle.effective_to),"
            "published_at=COALESCE(excluded.published_at,knowledge_lifecycle.published_at),"
            "reviewer_id=COALESCE(excluded.reviewer_id,knowledge_lifecycle.reviewer_id),"
            "meta_json=excluded.meta_json, updated_at=datetime('now')"
        ),
        {
            "tt": target_type, "ti": target_id, "ks": status,
            "rt": relation_type, "ri": related_id,
            "ef": effective_from, "et": effective_to, "pa": published_at,
            "rv": reviewer_id, "mj": json.dumps(meta or {}, ensure_ascii=False),
        },
    )
    return get(db, target_type, target_id)  # type: ignore[return-value]


def get(db: Session, target_type: str, target_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM knowledge_lifecycle WHERE target_type=:tt AND target_id=:ti"),
        {"tt": target_type, "ti": target_id},
    ).mappings().first()
    return dict(row) if row else None


# ---------------- conflict_report ----------------

def list_conflicts(db: Session, status: str | None, max_clearance: int,
                   limit: int, offset: int) -> tuple[list[dict], int]:
    where = "classification <= :mc"
    params: dict[str, Any] = {"mc": max_clearance}
    if status:
        where += " AND status=:st"
        params["st"] = status
    total = db.execute(
        text(f"SELECT COUNT(*) FROM conflict_report WHERE {where}"), params
    ).scalar_one()
    rows = db.execute(
        text(f"SELECT * FROM conflict_report WHERE {where} ORDER BY id DESC LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total


def insert_conflict(db: Session, *, conflict_type: str, subject: str,
                    source_a: str | None, source_b: str | None, difference: str | None,
                    suggestion: str | None, classification: int) -> int:
    r = db.execute(
        text(
            "INSERT INTO conflict_report(conflict_type,subject,source_a,source_b,difference,"
            "suggestion,classification,status,created_at,updated_at) "
            "VALUES(:ct,:sj,:sa,:sb,:df,:sg,:cl,'open',datetime('now'),datetime('now'))"
        ),
        {"ct": conflict_type, "sj": subject, "sa": source_a, "sb": source_b,
         "df": difference, "sg": suggestion, "cl": classification},
    )
    return r.lastrowid  # type: ignore[return-value]


def decide_conflict(db: Session, conflict_id: int, decision: str, decided_by: int) -> dict | None:
    db.execute(
        text(
            "UPDATE conflict_report SET status=:st, decision=:d, decided_by=:db, "
            "updated_at=datetime('now') WHERE id=:id"
        ),
        {"st": "resolved" if decision == "resolved" else "dismissed",
         "d": decision, "db": decided_by, "id": conflict_id},
    )
    return get_conflict(db, conflict_id)


def get_conflict(db: Session, conflict_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM conflict_report WHERE id=:id"), {"id": conflict_id}
    ).mappings().first()
    return dict(row) if row else None

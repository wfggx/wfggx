"""用户仓储：只负责 users 表的数据访问。"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_by_id(db: Session, user_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM users WHERE id=:id AND deleted_at IS NULL"),
        {"id": user_id},
    ).mappings().first()
    return dict(row) if row else None


def get_by_username(db: Session, username: str) -> dict | None:
    row = db.execute(
        text("SELECT * FROM users WHERE username=:u AND deleted_at IS NULL"),
        {"u": username},
    ).mappings().first()
    return dict(row) if row else None


def create(
    db: Session,
    username: str,
    display_name: str,
    password_hash: str,
    role: str,
    max_clearance: int,
) -> dict:
    now = _now()
    result = db.execute(
        text(
            "INSERT INTO users(username, display_name, password_hash, role, max_clearance, "
            "active, created_at, updated_at) "
            "VALUES (:u,:dn,:ph,:r,:mc,1,:ca,:ua)"
        ),
        {"u": username, "dn": display_name, "ph": password_hash, "r": role,
         "mc": max_clearance, "ca": now, "ua": now},
    )
    db.flush()
    return get_by_id(db, result.lastrowid)  # type: ignore[arg-type]


def list_users(db: Session, max_clearance: int) -> list[dict]:
    """按密级过滤：只返回 max_clearance 以内的用户（防侧信道）。"""
    rows = db.execute(
        text(
            "SELECT id, username, display_name, role, max_clearance, active, created_at "
            "FROM users WHERE deleted_at IS NULL AND max_clearance <= :mc ORDER BY id"
        ),
        {"mc": max_clearance},
    ).mappings().all()
    return [dict(r) for r in rows]


def update_clearance(db: Session, user_id: int, new_clearance: int) -> None:
    db.execute(
        text("UPDATE users SET max_clearance=:mc, updated_at=:u WHERE id=:id"),
        {"mc": new_clearance, "u": _now(), "id": user_id},
    )
    db.flush()

"""视图仓储：dodaf_viewpoint / dodaf_view / view_display_config / view_blueprint。"""
from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.orm import Session


def list_viewpoints(db: Session) -> list[dict]:
    rows = db.execute(
        text("SELECT * FROM dodaf_viewpoint ORDER BY sort_order, id")
    ).mappings().all()
    return [dict(r) for r in rows]


def list_views(db: Session, viewpoint_id: int | None, coverage: str | None) -> list[dict]:
    where, params = "1=1", {}
    if viewpoint_id:
        where += " AND viewpoint_id=:vp"; params["vp"] = viewpoint_id
    if coverage:
        where += " AND coverage=:cv"; params["cv"] = coverage
    rows = db.execute(
        text(f"SELECT * FROM dodaf_view WHERE {where} ORDER BY viewpoint_id, sort_order, id"),
        params,
    ).mappings().all()
    return [dict(r) for r in rows]


def get_view(db: Session, code: str) -> dict | None:
    row = db.execute(
        text("SELECT * FROM dodaf_view WHERE code=:c"), {"c": code}
    ).mappings().first()
    return dict(row) if row else None


def view_rows(db: Session, code: str, max_clearance: int, cap: int = 60) -> list[dict]:
    """视图投影：instance_view 关联实例，密级过滤，按 cap 截断。"""
    rows = db.execute(
        text(
            "SELECT i.id, i.label, i.ontology_node_id, i.layer, i.classification, "
            "i.lifecycle_state, i.confidence "
            "FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "
            "WHERE iv.view_code=:c AND i.classification <= :mc "
            "AND i.deleted_at IS NULL ORDER BY i.id LIMIT :cap"
        ),
        {"c": code, "mc": max_clearance, "cap": cap},
    ).mappings().all()
    return [dict(r) for r in rows]


def get_blueprint(db: Session, code: str) -> dict | None:
    row = db.execute(
        text("SELECT * FROM view_blueprint WHERE view_code=:c"), {"c": code}
    ).mappings().first()
    return dict(row) if row else None


def put_blueprint(db: Session, code: str, blueprint: dict, status: str = "draft") -> dict:
    db.execute(
        text(
            "INSERT INTO view_blueprint(view_code,blueprint_json,status,updated_at) "
            "VALUES(:c,:b,:s,datetime('now')) "
            "ON CONFLICT(view_code) DO UPDATE SET "
            "blueprint_json=excluded.blueprint_json, status=excluded.status, "
            "updated_at=datetime('now')"
        ),
        {"c": code, "b": json.dumps(blueprint, ensure_ascii=False), "s": status},
    )
    return get_blueprint(db, code)  # type: ignore[return-value]

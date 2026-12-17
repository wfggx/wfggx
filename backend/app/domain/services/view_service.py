"""视图服务（M4）：视角/视图列表、视图投影（gap 三件套）、蓝图。"""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.infrastructure.repositories import view_repo


def viewpoints(db: Session) -> list[dict]:
    return [{
        "id": r["id"], "code": r["code"],
        "nameZh": r["name_zh"], "nameEn": r["name_en"],
    } for r in view_repo.list_viewpoints(db)]


def views(db: Session, viewpoint_id: int | None, coverage: str | None) -> list[dict]:
    return [{
        "code": r["code"], "viewpointId": r["viewpoint_id"],
        "nameZh": r["name_zh"], "definition": r["definition"],
        "questionZh": r["question_zh"], "coverage": r["coverage"],
        "coverageLabel": r["coverage_label"], "kind": r["kind"],
        "whyGap": r.get("why_gap"), "needSource": r.get("need_source"),
        "related": r.get("related"),
    } for r in view_repo.list_views(db, viewpoint_id, coverage)]


def view_rows(db: Session, code: str, max_clearance: int) -> dict:
    """视图投影；gap 视图返回空 rows + 三件套说明。"""
    view = view_repo.get_view(db, code)
    if not view:
        raise NotFoundError("视图不存在")
    cap = view.get("cap") or 60
    rows = view_repo.view_rows(db, code, max_clearance, cap)
    gap_notice = None
    if view["coverage"] == "gap":
        gap_notice = {
            "whyGap": view.get("why_gap") or "",
            "needSource": view.get("need_source") or "",
            "related": view.get("related") or "",
        }
        rows = []  # gap 视图无数据投影
    return {
        "viewCode": code,
        "coverage": view["coverage"],
        "rows": [{
            "id": r["id"], "label": r["label"],
            "ontologyNodeId": r["ontology_node_id"], "layer": r["layer"],
            "classification": r["classification"],
            "lifecycleState": r["lifecycle_state"], "confidence": r["confidence"],
        } for r in rows],
        "gapNotice": gap_notice,
    }


def get_blueprint(db: Session, code: str) -> dict:
    view = view_repo.get_view(db, code)
    if not view:
        raise NotFoundError("视图不存在")
    row = view_repo.get_blueprint(db, code)
    return {
        "viewCode": code,
        "blueprint": json.loads(row["blueprint_json"]) if row else {},
        "status": row["status"] if row else "draft",
    }


def put_blueprint(db: Session, code: str, blueprint: dict, status: str) -> dict:
    view = view_repo.get_view(db, code)
    if not view:
        raise NotFoundError("视图不存在")
    row = view_repo.put_blueprint(db, code, blueprint, status)
    return {
        "viewCode": code,
        "blueprint": json.loads(row["blueprint_json"]),
        "status": row["status"],
    }

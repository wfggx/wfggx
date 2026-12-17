"""裁剪仓储：knowledge_subset 12 项 manifest 生成/落库/查询。"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

# manifest 12 列（顺序与 S10 对齐）
MANIFEST_COLUMNS = [
    "manifest_ontology_json", "manifest_instances_json", "manifest_views_json",
    "manifest_terms_json", "manifest_evidence_json", "manifest_versions_json",
    "manifest_conditions_json", "manifest_classification_json",
    "manifest_consistency_json", "manifest_changelog_json",
    "manifest_queries_json", "manifest_visual_json",
]
# 与列一一对应的 12 个逻辑键（S10 / SubsetManifest）
MANIFEST_KEYS = [
    "ontology", "instances", "views", "terms", "evidenceIndex", "versions",
    "conditions", "classification", "consistencyReport", "changelog",
    "queryTemplates", "visualConfig",
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _j(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def create(db: Session, *, name: str, owner_id: int, filters: dict,
           manifest: dict[str, Any], classification: int, publish: bool) -> dict:
    """生成裁剪包。publish=true 时要求 12 项齐全，否则抛 ContractViolationError。"""
    from app.core.errors import ContractViolationError

    cols = {c: _j(manifest.get(k)) for c, k in zip(MANIFEST_COLUMNS, MANIFEST_KEYS)}
    # S10：12 项齐全 = 每列有值（非 NULL）；空数组/空对象是合法的"该项为空"，不算缺项
    filled = sum(1 for c in MANIFEST_COLUMNS if cols[c] != "null")
    if publish and filled < 12:
        missing = [c for c in MANIFEST_COLUMNS if cols[c] == "null"]
        raise ContractViolationError(
            "裁剪包 12 项 manifest 未齐全，禁止发布",
            violations=[{
                "rule": "S10", "severity": "error", "target_id": "",
                "message_zh": f"缺少 {len(missing)} 项: {', '.join(missing)}",
            }],
        )
    status = "published" if publish and filled == 12 else "draft"
    published_at = _now() if status == "published" else None
    placeholders = ", ".join(f":{c}" for c in MANIFEST_COLUMNS)
    col_list = ", ".join(MANIFEST_COLUMNS)
    sql = (
        "INSERT INTO knowledge_subset(name,owner_id,filters_json,scope,classification,"
        f"{col_list},status,published_at,created_at,updated_at) "
        f"VALUES(:name,:owner,:filters,'local_view',:cl,{placeholders},:status,:pa,:ca,:ua)"
    )
    params = {
        "name": name, "owner": owner_id, "filters": _j(filters), "cl": classification,
        **cols, "status": status, "pa": published_at, "ca": _now(), "ua": _now(),
    }
    r = db.execute(text(sql), params)
    return get(db, r.lastrowid)  # type: ignore[arg-type]


def get(db: Session, sid: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM knowledge_subset WHERE id=:i"), {"i": sid}
    ).mappings().first()
    return dict(row) if row else None


def _completeness(row: dict) -> int:
    return sum(1 for c in MANIFEST_COLUMNS if row.get(c) not in (None, "", "null"))


def to_dto(row: dict) -> dict:
    return {
        "id": row["id"], "name": row["name"], "status": row["status"],
        "classification": row["classification"],
        "completeness": _completeness(row), "createdAt": row["created_at"],
    }


def list_all(db: Session, max_clearance: int) -> list[dict]:
    rows = db.execute(
        text("SELECT * FROM knowledge_subset WHERE classification <= :mc ORDER BY id DESC"),
        {"mc": max_clearance},
    ).mappings().all()
    return [to_dto(dict(r)) for r in rows]


def manifest_of(row: dict) -> dict[str, Any]:
    """按 12 项键名还原 manifest（用于导出）。"""
    out: dict[str, Any] = {}
    for key, col in zip(MANIFEST_KEYS, MANIFEST_COLUMNS):
        raw = row.get(col)
        if raw:
            try:
                out[key] = json.loads(raw)
            except (ValueError, TypeError):
                out[key] = raw
    return out


def filters_of(row: dict) -> dict:
    try:
        return json.loads(row.get("filters_json") or "{}")
    except (ValueError, TypeError):
        return {}

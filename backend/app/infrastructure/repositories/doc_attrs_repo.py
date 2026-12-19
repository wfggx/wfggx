"""文档管理属性仓储：属性读写 + 画像标签。"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.repositories.repo_common import _now

_ATTR_FIELDS = {
    "title": "title", "doc_no": "doc_no", "revision_no": "revision_no",
    "issuing_org": "issuing_org", "effective_from": "effective_from",
    "effective_to": "effective_to", "language": "language",
    "classification": "classification",
}


def get_attributes(db: Session, document_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM document WHERE id=:id AND deleted_at IS NULL"), {"id": document_id}
    ).mappings().first()
    if not row:
        return None
    d = dict(row)
    ver = db.execute(
        text("SELECT id FROM document_version WHERE document_id=:d "
             "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}
    ).first()
    profile = None
    if ver:
        prow = db.execute(
            text("SELECT domain_tags_json,business_types_json,level_tags_json FROM doctrine_profile "
                 "WHERE version_id=:v"), {"v": ver[0]}
        ).mappings().first()
        if prow:
            profile = {
                "domainTags": json.loads(prow["domain_tags_json"] or "[]"),
                "businessTypes": json.loads(prow["business_types_json"] or "[]"),
                "levelTags": json.loads(prow["level_tags_json"] or "[]"),
            }
    return {
        "id": d["id"], "title": d["title"], "docNo": d.get("doc_no"),
        "revisionNo": d.get("revision_no"), "issuingOrg": d.get("issuing_org"),
        "effectiveFrom": d.get("effective_from"), "effectiveTo": d.get("effective_to"),
        "language": d.get("language"), "classification": d["classification"],
        "fmt": d["fmt"], "pageCount": d.get("page_count"),
        "versionId": ver[0] if ver else None,
        "tags": profile or {"domainTags": [], "businessTypes": [], "levelTags": []},
    }


def patch_attributes(db: Session, document_id: int, data: dict) -> dict | None:
    sets, params = [], {"id": document_id}
    for key, col in _ATTR_FIELDS.items():
        if key in data and data[key] is not None:
            sets.append(f"{col}=:{key}")
            params[key] = data[key]
    if sets:
        sets.append("updated_at=:ua")
        params["ua"] = _now()
        db.execute(text(f"UPDATE document SET {','.join(sets)} WHERE id=:id"), params)
    tag_fields = {k: data[k] for k in ("domain_tags", "business_types", "level_tags") if k in data and data[k] is not None}
    if tag_fields:
        ver = db.execute(
            text("SELECT id FROM document_version WHERE document_id=:d "
                 "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}
        ).first()
        if ver:
            cols = {
                "domain_tags": "domain_tags_json", "business_types": "business_types_json",
                "level_tags": "level_tags_json",
            }
            tsets, tparams = [], {"v": ver[0]}
            for k, v in tag_fields.items():
                tsets.append(f"{cols[k]}=:{k}")
                tparams[k] = json.dumps(v, ensure_ascii=False)
            db.execute(
                text(f"UPDATE doctrine_profile SET {','.join(tsets)}, updated_at=:ua WHERE version_id=:v"),
                {**tparams, "ua": _now()},
            )
    return get_attributes(db, document_id)

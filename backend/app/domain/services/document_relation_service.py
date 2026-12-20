"""文档之间的关系治理：分级 / 关联 / 替代 / 派生 / 影响 / 冲突。

密级规则：关系可见性取两端文档密级的最大值；任一端超出用户密级则整条不可见。
分级规则：hierarchy 的 target 为子文档，只允许一个父文档。
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.domain.services import audit_service

RELATION_TYPES = {"hierarchy", "reference", "supersedes", "derived", "impact", "conflict"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_relations(db: Session, *, document_id: int | None, max_clearance: int) -> list[dict]:
    where = [
        "r.deleted_at IS NULL", "ds.deleted_at IS NULL", "dt.deleted_at IS NULL",
        "MAX(ds.classification, dt.classification) <= :mc",
    ]
    params: dict = {"mc": max_clearance}
    if document_id:
        where.append("(r.source_id=:d OR r.target_id=:d)")
        params["d"] = document_id
    rows = db.execute(text(
        "SELECT r.*, ds.title AS source_title, ds.doc_no AS source_doc_no, "
        "ds.classification AS source_classification, dt.title AS target_title, "
        "dt.doc_no AS target_doc_no, dt.classification AS target_classification "
        "FROM document_relation r "
        "JOIN document ds ON ds.id=r.source_id JOIN document dt ON dt.id=r.target_id "
        f"WHERE {' AND '.join(where)} ORDER BY r.id"
    ), params).mappings().all()
    return [dict(r) for r in rows]


def add_relation(db: Session, *, source_id: int, target_id: int, relation_type: str,
                 note: str | None, user_id: int, user_name: str,
                 max_clearance: int) -> dict:
    if relation_type not in RELATION_TYPES:
        raise BadRequestError("关系类型不合法")
    if source_id == target_id:
        raise BadRequestError("文档不能与自身建立关系")
    docs = db.execute(text(
        "SELECT id,title,classification FROM document "
        "WHERE id IN (:a,:b) AND deleted_at IS NULL"
    ), {"a": source_id, "b": target_id}).mappings().all()
    if len(docs) != 2 or any(d["classification"] > max_clearance for d in docs):
        raise NotFoundError("文档不存在或密级不足")
    if relation_type == "hierarchy":
        exists = db.execute(text(
            "SELECT 1 FROM document_relation WHERE target_id=:t AND relation_type='hierarchy' "
            "AND deleted_at IS NULL"
        ), {"t": target_id}).first()
        if exists:
            raise ConflictError("该文档已有父级，分级关系只允许单父")
    now = _now()
    try:
        db.execute(text(
            "INSERT INTO document_relation(source_id,target_id,relation_type,note,created_by,"
            "created_at,updated_at) VALUES(:s,:t,:r,:n,:u,:c,:u2)"
        ), {"s": source_id, "t": target_id, "r": relation_type, "n": note,
            "u": user_id, "c": now, "u2": now})
    except Exception as exc:
        raise ConflictError("相同文档关系已存在") from exc
    rid = db.execute(text("SELECT last_insert_rowid()")).scalar_one()
    audit_service.record(db, user_id, user_name, "document_relation_add", "document_relation",
                         resource_id=str(rid), after={"source": source_id, "target": target_id,
                                                      "type": relation_type, "note": note},
                         clearance=max(d["classification"] for d in docs))
    db.commit()
    return {"id": int(rid), "sourceId": source_id, "targetId": target_id,
            "relationType": relation_type, "note": note}


def delete_relation(db: Session, *, relation_id: int, user_id: int, user_name: str,
                    max_clearance: int) -> None:
    row = db.execute(text(
        "SELECT r.*, MAX(ds.classification,dt.classification) AS clr "
        "FROM document_relation r JOIN document ds ON ds.id=r.source_id "
        "JOIN document dt ON dt.id=r.target_id WHERE r.id=:i AND r.deleted_at IS NULL"
    ), {"i": relation_id}).mappings().first()
    if not row or row["clr"] > max_clearance:
        raise NotFoundError("文档关系不存在或密级不足")
    db.execute(text("UPDATE document_relation SET deleted_at=:t WHERE id=:i"),
               {"t": _now(), "i": relation_id})
    audit_service.record(db, user_id, user_name, "document_relation_delete", "document_relation",
                         resource_id=str(relation_id), before=dict(row), after={"deleted": True},
                         clearance=int(row["clr"]))
    db.commit()

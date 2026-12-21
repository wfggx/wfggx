"""文档仓储：document / version / paragraph / profile / structure_node 数据访问。"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------- 幂等键 ----------------

def get_idempotency(db: Session, key: str) -> dict | None:
    row = db.execute(
        text("SELECT idempotency_key, result_json FROM idempotency_store WHERE idempotency_key=:k"),
        {"k": key},
    ).mappings().first()
    return dict(row) if row else None


def save_idempotency(db: Session, key: str, result: dict) -> None:
    db.execute(
        text("INSERT OR IGNORE INTO idempotency_store(idempotency_key, result_json, created_at) "
             "VALUES (:k,:r,:c)"),
        {"k": key, "r": json.dumps(result, ensure_ascii=False), "c": _now()},
    )


# ---------------- document ----------------

def find_by_hash(db: Session, file_hash: str) -> dict | None:
    row = db.execute(
        text("SELECT * FROM document WHERE file_hash=:h AND deleted_at IS NULL"),
        {"h": file_hash},
    ).mappings().first()
    return dict(row) if row else None


def create_document(db: Session, *, title: str, doc_no: str | None, revision_no: str | None,
                    issuing_org: str | None, language: str, classification: int,
                    file_hash: str, source_path: str, fmt: str, page_count: int | None) -> dict:
    now = _now()
    r = db.execute(
        text(
            "INSERT INTO document(title,doc_no,revision_no,issuing_org,language,classification,"
            "file_hash,source_path,fmt,page_count,created_at,updated_at) "
            "VALUES(:t,:dn,:rn,:io,:lang,:cl,:fh,:sp,:fmt,:pc,:ca,:ua)"
        ),
        {"t": title, "dn": doc_no, "rn": revision_no, "io": issuing_org, "lang": language,
         "cl": classification, "fh": file_hash, "sp": source_path, "fmt": fmt,
         "pc": page_count, "ca": now, "ua": now},
    )
    return {"id": r.lastrowid}


def create_version(db: Session, document_id: int, version_no: int, version_type: str,
                   language: str, file_hash: str, page_count: int | None) -> dict:
    r = db.execute(
        text(
            "INSERT INTO document_version(document_id,version_no,version_type,language,file_hash,"
            "page_count,created_at) VALUES(:d,:vn,:vt,:lang,:fh,:pc,:ca)"
        ),
        {"d": document_id, "vn": version_no, "vt": version_type, "lang": language,
         "fh": file_hash, "pc": page_count, "ca": _now()},
    )
    return {"id": r.lastrowid}


_LATEST_VERSION = (
    "(SELECT id FROM document_version dv WHERE dv.document_id=document.id "
    "ORDER BY dv.version_no DESC, dv.id DESC LIMIT 1) AS version_id"
)


def list_documents(db: Session, max_clearance: int, limit: int, offset: int,
                   q: str | None = None) -> tuple[list[dict], int]:
    where = "deleted_at IS NULL AND classification <= :mc"
    params: dict[str, object] = {"mc": max_clearance}
    if q:
        where += " AND (title LIKE :q OR doc_no LIKE :q)"
        params["q"] = f"%{q}%"
    total = db.execute(
        text(f"SELECT COUNT(*) FROM document WHERE {where}"), params
    ).scalar_one()
    rows = db.execute(
        text(
            f"SELECT document.*, {_LATEST_VERSION}, "
            "(SELECT COUNT(*) FROM translation t WHERE t.document_id=document.id) AS translation_count "
            f"FROM document WHERE {where} "
            "ORDER BY document.id DESC LIMIT :lim OFFSET :off"
        ),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total


def get_document(db: Session, doc_id: int, max_clearance: int) -> dict | None:
    row = db.execute(
        text(f"SELECT *, {_LATEST_VERSION}, "
             "(SELECT COUNT(*) FROM translation t WHERE t.document_id=document.id) AS translation_count "
             "FROM document "
             "WHERE id=:id AND deleted_at IS NULL AND classification <= :mc"),
        {"id": doc_id, "mc": max_clearance},
    ).mappings().first()
    return dict(row) if row else None


def get_version(db: Session, version_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM document_version WHERE id=:id"), {"id": version_id}
    ).mappings().first()
    return dict(row) if row else None


def soft_delete(db: Session, doc_id: int) -> bool:
    """软删文档：写 deleted_at。关联的版本/段落/画像保留，便于审计追溯。"""
    now = _now()
    r = db.execute(
        text("UPDATE document SET deleted_at=:now, updated_at=:now "
             "WHERE id=:id AND deleted_at IS NULL"),
        {"id": doc_id, "now": now},
    )
    if r.rowcount > 0:
        db.execute(text(
            "UPDATE document_relation SET deleted_at=:now WHERE deleted_at IS NULL "
            "AND (source_id=:id OR target_id=:id)"), {"id": doc_id, "now": now})
    return r.rowcount > 0


def count_impact(db: Session, doc_id: int) -> dict:
    """统计文档删除影响面：版本/段落/实例/证据数量，供前端提示。"""
    versions = [r[0] for r in db.execute(
        text("SELECT id FROM document_version WHERE document_id=:d"), {"d": doc_id}
    ).fetchall()]
    relations = db.execute(
        text("SELECT COUNT(*) FROM document_relation WHERE deleted_at IS NULL "
             "AND (source_id=:d OR target_id=:d)"), {"d": doc_id}
    ).scalar_one()
    if not versions:
        return {"versions": 0, "paragraphs": 0, "instances": 0,
                "evidence": 0, "relatedDocs": int(relations)}
    ph = ",".join(f":v{i}" for i in range(len(versions)))
    params = {f"v{i}": v for i, v in enumerate(versions)}
    paragraphs = db.execute(
        text(f"SELECT COUNT(*) FROM paragraph WHERE version_id IN ({ph})"), params
    ).scalar_one()
    instances = db.execute(
        text(f"SELECT COUNT(*) FROM instance WHERE version_id IN ({ph}) AND deleted_at IS NULL"), params
    ).scalar_one()
    evidence = db.execute(
        text(f"SELECT COUNT(*) FROM evidence e JOIN paragraph p ON e.paragraph_id=p.id "
             f"WHERE p.version_id IN ({ph})"), params
    ).scalar_one()
    return {"versions": len(versions), "paragraphs": paragraphs,
            "instances": instances, "evidence": evidence, "relatedDocs": int(relations)}


# ---------------- paragraph / structure ----------------

def replace_paragraphs(db: Session, version_id: int, paragraphs: list[dict]) -> None:
    db.execute(text("DELETE FROM paragraph WHERE version_id=:v"), {"v": version_id})
    db.execute(
        text("DELETE FROM document_structure_node WHERE version_id=:v"), {"v": version_id}
    )
    now = _now()
    for p in paragraphs:
        db.execute(
            text(
                "INSERT INTO paragraph(document_id,version_id,para_index,page_no,text,char_start,"
                "char_end,created_at,updated_at) "
                "VALUES(:d,:v,:pi,:pn,:tx,:cs,:ce,:ca,:ua)"
            ),
            {"d": p["document_id"], "v": version_id, "pi": p["para_index"],
             "pn": p["page_no"], "tx": p["text"], "cs": p["char_start"],
             "ce": p["char_end"], "ca": now, "ua": now},
        )
    # 结构树根：每页一个 section 节点
    pages = sorted({p["page_no"] for p in paragraphs})
    for i, page in enumerate(pages):
        db.execute(
            text(
                "INSERT INTO document_structure_node(version_id,parent_id,node_type,title,page_no,"
                "sort_order,created_at) VALUES(:v,NULL,'section',:t,:pn,:so,:ca)"
            ),
            {"v": version_id, "t": f"第 {page} 页", "pn": page, "so": i, "ca": now},
        )


def count_paragraphs(db: Session, version_id: int) -> tuple[int, int]:
    pc = db.execute(
        text("SELECT COUNT(*) FROM paragraph WHERE version_id=:v"), {"v": version_id}
    ).scalar_one()
    sc = db.execute(
        text("SELECT COUNT(*) FROM document_structure_node WHERE version_id=:v"),
        {"v": version_id},
    ).scalar_one()
    return pc, sc


def list_paragraphs(db: Session, version_id: int, page_no: int | None, limit: int, offset: int) -> tuple[list[dict], int]:
    where = "version_id=:v"
    params: dict[str, Any] = {"v": version_id}
    if page_no is not None:
        where += " AND page_no=:pn"
        params["pn"] = page_no
    total = db.execute(text(f"SELECT COUNT(*) FROM paragraph WHERE {where}"), params).scalar_one()
    rows = db.execute(
        text(f"SELECT * FROM paragraph WHERE {where} ORDER BY para_index LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total


# ---------------- profile ----------------

def get_profile(db: Session, version_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM doctrine_profile WHERE version_id=:v"), {"v": version_id}
    ).mappings().first()
    return dict(row) if row else None


def upsert_profile(db: Session, version_id: int, data: dict, confirm: bool, user_id: int) -> dict:
    existing = get_profile(db, version_id)
    status = "confirmed" if confirm else "draft"
    now = _now()
    fields = {
        "doc_no": data.get("doc_no"),
    }
    # 简化：用显式字段映射
    payload = {
        "v": version_id,
        "dn": data.get("doc_no"),
        "rn": data.get("revision_no"),
        "io": data.get("issuing_org"),
        "ef": data.get("effective_from"),
        "et": data.get("effective_to"),
        "dt": json.dumps(data.get("domain_tags", []), ensure_ascii=False),
        "bt": json.dumps(data.get("business_types", []), ensure_ascii=False),
        "lt": json.dumps(data.get("level_tags", []), ensure_ascii=False),
        "cl": data["classification"],
        "st": status,
        "cb": user_id if confirm else None,
        "ct": now if confirm else None,
        "ua": now,
    }
    if existing:
        db.execute(
            text(
                "UPDATE doctrine_profile SET doc_no=:dn, revision_no=:rn, issuing_org=:io,"
                "effective_from=:ef, effective_to=:et, domain_tags_json=:dt,"
                "business_types_json=:bt, level_tags_json=:lt, classification=:cl,"
                "profile_status=:st, confirmed_by=:cb, confirmed_at=:ct, updated_at=:ua "
                "WHERE version_id=:v"
            ),
            payload,
        )
    else:
        db.execute(
            text(
                "INSERT INTO doctrine_profile(version_id,doc_no,revision_no,issuing_org,"
                "effective_from,effective_to,domain_tags_json,business_types_json,level_tags_json,"
                "classification,profile_status,confirmed_by,confirmed_at,created_at,updated_at) "
                "VALUES(:v,:dn,:rn,:io,:ef,:et,:dt,:bt,:lt,:cl,:st,:cb,:ct,:ua,:ua)"
            ),
            payload,
        )
    return get_profile(db, version_id)  # type: ignore[return-value]

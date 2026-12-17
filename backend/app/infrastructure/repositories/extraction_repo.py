"""抽取仓储：extraction_job / extraction_result / evidence 数据访问。"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------- job ----------------

def get_job_by_key(db: Session, key: str) -> dict | None:
    row = db.execute(
        text("SELECT * FROM extraction_job WHERE idempotency_key=:k"), {"k": key}
    ).mappings().first()
    return dict(row) if row else None


def get_job(db: Session, job_id: int) -> dict | None:
    row = db.execute(text("SELECT * FROM extraction_job WHERE id=:id"), {"id": job_id}).mappings().first()
    return dict(row) if row else None


def create_job(db: Session, *, document_id: int, version_id: int, key: str,
               source_range: dict, params: dict) -> dict:
    r = db.execute(
        text(
            "INSERT INTO extraction_job(document_id,version_id,status,idempotency_key,"
            "source_range_json,params_json,progress_json,degraded_from_json,created_at) "
            "VALUES(:d,:v,'pending',:k,:sr,:pj,:pg,'[]',:ca)"
        ),
        {"d": document_id, "v": version_id, "k": key,
         "sr": json.dumps(source_range, ensure_ascii=False),
         "pj": json.dumps(params, ensure_ascii=False),
         "pg": json.dumps({"total": 0, "done": 0, "failed": 0}), "ca": _now()},
    )
    return get_job(db, r.lastrowid)  # type: ignore[return-value]


def update_job(db: Session, job_id: int, **fields: Any) -> None:
    allowed = {"status", "channel_used", "degraded_from_json", "progress_json",
               "error_json", "started_at", "finished_at"}
    sets, params = [], {"id": job_id}
    for k, v in fields.items():
        if k in allowed:
            sets.append(f"{k}=:{k}")
            params[k] = v
    if sets:
        db.execute(text(f"UPDATE extraction_job SET {','.join(sets)} WHERE id=:id"), params)


# ---------------- result ----------------

def insert_result(db: Session, *, job_id: int, para_id: int, source_channel: str,
                  provider: str | None, confidence: float | None, payload: dict,
                  conforms: bool, violations: list[dict]) -> int:
    r = db.execute(
        text(
            "INSERT INTO extraction_result(job_id,para_id,source_channel,provider,confidence,"
            "payload_json,conforms,violations_json,review_status,created_at) "
            "VALUES(:j,:p,:sc,:pv,:cf,:pl,:co,:vj,'pending',:ca)"
        ),
        {"j": job_id, "p": para_id, "sc": source_channel, "pv": provider, "cf": confidence,
         "pl": json.dumps(payload, ensure_ascii=False), "co": int(conforms),
         "vj": json.dumps(violations, ensure_ascii=False), "ca": _now()},
    )
    return r.lastrowid


def insert_evidence(db: Session, *, result_id: int, para_id: int, quote: str,
                    char_start: int, char_end: int, page_no: int, source_hash: str) -> None:
    import hashlib
    h = source_hash or hashlib.sha256(quote.encode("utf-8")).hexdigest()
    db.execute(
        text(
            "INSERT INTO evidence(result_id,paragraph_id,quote,char_start,char_end,page_no,"
            "source_hash,created_at) VALUES(:r,:p,:q,:cs,:ce,:pn,:sh,:ca)"
        ),
        {"r": result_id, "p": para_id, "q": quote, "cs": char_start, "ce": char_end,
         "pn": page_no, "sh": h, "ca": _now()},
    )


def list_results(db: Session, job_id: int, conforms: int | None, review_status: str | None,
                 limit: int, offset: int) -> tuple[list[dict], int]:
    where = "r.job_id=:j"
    params: dict[str, Any] = {"j": job_id}
    if conforms is not None:
        where += " AND r.conforms=:co"
        params["co"] = conforms
    if review_status:
        where += " AND r.review_status=:rs"
        params["rs"] = review_status
    total = db.execute(
        text(f"SELECT COUNT(*) FROM extraction_result r WHERE {where}"), params
    ).scalar_one()
    rows = db.execute(
        text(
            f"SELECT r.*, p.page_no AS page_no, p.text AS para_text "
            f"FROM extraction_result r LEFT JOIN paragraph p ON p.id=r.para_id "
            f"WHERE {where} ORDER BY r.id LIMIT :lim OFFSET :off"
        ),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total

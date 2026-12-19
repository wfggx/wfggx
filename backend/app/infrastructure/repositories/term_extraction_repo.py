"""术语定向抽取仓储：抽取任务生命周期 + 候选结果查询。"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.repositories.repo_common import _now


def create_term_job(db: Session, *, document_id: int, version_id: int,
                    term_count: int, params: dict, user_id: int) -> int:
    r = db.execute(
        text("INSERT INTO term_extraction_job(document_id,version_id,status,term_count,"
             "params_json,created_by,created_at) VALUES(:d,:v,'running',:tc,:p,:u,:ca)"),
        {"d": document_id, "v": version_id, "tc": term_count,
         "p": json.dumps(params, ensure_ascii=False), "u": user_id, "ca": _now()},
    )
    return r.lastrowid


def set_term_job_extraction_id(db: Session, job_id: int, extraction_job_id: int,
                               params: dict) -> None:
    """回填术语任务关联的抽取 job id（结果容器），供结果查询/提升精确定位。"""
    db.execute(
        text("UPDATE term_extraction_job SET params_json=:p WHERE id=:id"),
        {"p": json.dumps({**params, "extractionJobId": extraction_job_id}, ensure_ascii=False),
         "id": job_id},
    )


def get_term_job_extraction_id(db: Session, job_id: int) -> int | None:
    row = db.execute(
        text("SELECT params_json FROM term_extraction_job WHERE id=:id"), {"id": job_id}
    ).first()
    if not row:
        return None
    try:
        params = json.loads(row[0] or "{}")
    except (ValueError, TypeError):
        return None
    val = params.get("extractionJobId")
    return int(val) if val else None


def finish_term_job(db: Session, job_id: int, *, candidate_count: int,
                    instance_count: int, status: str = "done") -> None:
    db.execute(
        text("UPDATE term_extraction_job SET status=:s, candidate_count=:c, instance_count=:i, "
             "finished_at=:f WHERE id=:id"),
        {"s": status, "c": candidate_count, "i": instance_count, "f": _now(), "id": job_id},
    )


def get_term_job(db: Session, job_id: int) -> dict | None:
    row = db.execute(text("SELECT * FROM term_extraction_job WHERE id=:id"), {"id": job_id}).mappings().first()
    if not row:
        return None
    d = dict(row)
    return {
        "id": d["id"], "documentId": d["document_id"], "versionId": d["version_id"],
        "status": d["status"], "termCount": d["term_count"],
        "candidateCount": d["candidate_count"], "instanceCount": d["instance_count"],
        "createdAt": d["created_at"], "finishedAt": d.get("finished_at"),
    }


def list_term_results(db: Session, job_id: int) -> list[dict]:
    rows = db.execute(
        text("SELECT r.*, p.text AS para_text, p.page_no AS page_no, "
             "(SELECT COUNT(*) FROM evidence e WHERE e.result_id=r.id) AS ev_count "
             "FROM extraction_result r LEFT JOIN paragraph p ON p.id=r.para_id "
             "WHERE r.job_id=:j ORDER BY r.id"),
        {"j": job_id},
    ).mappings().all()
    items = []
    for r in rows:
        d = dict(r)
        payload = json.loads(d["payload_json"] or "{}")
        items.append({
            "id": d["id"], "paraId": d.get("para_id"), "pageNo": d.get("page_no"),
            "label": payload.get("label"), "term": payload.get("term"),
            "sourceChannel": d["source_channel"], "provider": d.get("provider"),
            "confidence": d.get("confidence"), "conforms": bool(d["conforms"]),
            "reviewStatus": d["review_status"], "evidenceCount": d.get("ev_count", 0),
            "payload": payload,
        })
    return items

"""复核端点（段7）：队列、决策、冲突报告。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import lifecycle_service, review_service
from app.infrastructure.repositories import lifecycle_repo, review_repo
from app.schemas.review import ConflictItem, ConflictPage, ReviewQueueItem, ReviewQueuePage

router = APIRouter(prefix="/review", tags=["review"])
conflict_router = APIRouter(prefix="/conflicts", tags=["review"])


class DecisionBody(BaseModel):
    decision: str
    note: str | None = None
    changes: dict | None = None


class ConflictDecisionBody(BaseModel):
    decision: str
    note: str | None = None


def _enrich(db: Session, rows: list[dict]) -> dict[int, dict]:
    """批量补齐候选摘要（业务人员据此决策），按 target_id 分组，避免 N+1。"""
    result_ids = [r["target_id"] for r in rows if r["target_type"] == "extraction_result"]
    instance_ids = [r["target_id"] for r in rows if r["target_type"] == "instance"]
    enriched: dict[int, dict] = {}

    if result_ids:
        marks = ",".join(f":r{i}" for i in range(len(result_ids)))
        rp = {f"r{i}": v for i, v in enumerate(result_ids)}
        for row in db.execute(
            text(f"SELECT id, payload_json, confidence, conforms FROM extraction_result "
                 f"WHERE id IN ({marks})"), rp,
        ).mappings().all():
            p = {}
            try:
                p = json.loads(row["payload_json"] or "{}")
            except (ValueError, TypeError):
                pass
            dc = p.get("domainCheck") or {}
            enriched[row["id"]] = {
                "label": (p.get("label") or "").strip() or None,
                "confidence": row["confidence"], "conforms": bool(row["conforms"]),
                "taskCode": p.get("taskCode") or dc.get("taskCode"),
                "domainCoverage": dc.get("coverage"),
                "missingRoles": dc.get("missingRoles") or [],
            }
        # 证据：一条候选取一条代表性引文 + 计数
        for ev in db.execute(
            text(f"SELECT result_id, quote, page_no FROM evidence "
                 f"WHERE result_id IN ({marks}) ORDER BY id"), rp,
        ).mappings().all():
            e = enriched.setdefault(ev["result_id"], {})
            e.setdefault("evidenceQuote", (ev["quote"] or "")[:160] or None)
            e.setdefault("pageNo", ev["page_no"])
            e["evidenceCount"] = e.get("evidenceCount", 0) + 1

    if instance_ids:
        marks = ",".join(f":i{i}" for i in range(len(instance_ids)))
        ip = {f"i{i}": v for i, v in enumerate(instance_ids)}
        for row in db.execute(
            text(f"SELECT id, label, confidence FROM instance WHERE id IN ({marks})"), ip,
        ).mappings().all():
            enriched.setdefault(row["id"], {}).update({
                "label": row["label"], "confidence": row["confidence"],
            })
    return enriched


def _qdto(r: dict, extra: dict | None = None) -> dict:
    extra = extra or {}
    return ReviewQueueItem(
        id=r["id"], targetType=r["target_type"], targetId=r["target_id"],
        priority=r["priority"], status=r["status"], classification=r["classification"],
        createdAt=r.get("created_at"),
        label=extra.get("label"), evidenceQuote=extra.get("evidenceQuote"),
        pageNo=extra.get("pageNo"), confidence=extra.get("confidence"),
        conforms=extra.get("conforms"), evidenceCount=extra.get("evidenceCount", 0),
        taskCode=extra.get("taskCode"), domainCoverage=extra.get("domainCoverage"),
        missingRoles=extra.get("missingRoles") or [],
    ).model_dump(by_alias=True)


@router.get("/queue")
def list_queue(
    status: str | None = None, page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    rows, total = review_repo.list_queue(db, status, user.max_clearance, limit,
                                         max(0, (page - 1) * limit))
    enriched = _enrich(db, rows)
    dto = ReviewQueuePage(
        items=[_qdto(r, enriched.get(r["target_id"])) for r in rows],
        total=total, page=page, limit=limit,
    )
    return ok(dto.model_dump(by_alias=True))


@router.post("/{target_type}/{target_id}/decision")
def decide(
    target_type: str, target_id: int, body: DecisionBody, request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    result = review_service.decide(
        db, target_type=target_type, target_id=target_id, decision=body.decision,
        note=body.note, user_id=user.id, user_name=user.username,
        max_clearance=user.max_clearance, changes=body.changes,
    )
    db.commit()
    return ok(result)


@conflict_router.get("")
def list_conflicts(
    status: str | None = None, page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    rows, total = lifecycle_repo.list_conflicts(db, status, user.max_clearance, limit,
                                                max(0, (page - 1) * limit))
    items = [ConflictItem(
        id=r["id"], conflictType=r["conflict_type"], subject=r["subject"],
        status=r["status"], difference=r.get("difference"),
        suggestion=r.get("suggestion"), classification=r["classification"],
    ).model_dump(by_alias=True) for r in rows]
    return ok(ConflictPage(items=items, total=total, page=page,
                           limit=limit).model_dump(by_alias=True))


@conflict_router.post("/{conflict_id}/decision")
def decide_conflict(
    conflict_id: int, body: ConflictDecisionBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    conflict = lifecycle_repo.get_conflict(db, conflict_id)
    if not conflict:
        from app.core.errors import NotFoundError
        raise NotFoundError("冲突报告不存在")
    if conflict["classification"] > user.max_clearance:
        from app.core.errors import ForbiddenError
        raise ForbiddenError("无权限")
    row = lifecycle_repo.decide_conflict(db, conflict_id, body.decision, user.id)
    from app.domain.services import audit_service
    audit_service.record(db, user.id, user.username, "conflict_decision", "conflict",
                         resource_id=str(conflict_id), after={"decision": body.decision})
    db.commit()
    return ok(row)

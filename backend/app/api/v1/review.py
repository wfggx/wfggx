"""复核端点（段7）：队列、决策、冲突报告。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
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


def _qdto(r: dict) -> dict:
    return ReviewQueueItem(
        id=r["id"], targetType=r["target_type"], targetId=r["target_id"],
        priority=r["priority"], status=r["status"], classification=r["classification"],
        createdAt=r.get("created_at"),
    ).model_dump(by_alias=True)


@router.get("/queue")
def list_queue(
    status: str | None = None, page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    rows, total = review_repo.list_queue(db, status, user.max_clearance, limit,
                                         max(0, (page - 1) * limit))
    dto = ReviewQueuePage(items=[_qdto(r) for r in rows], total=total,
                          page=page, limit=limit)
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

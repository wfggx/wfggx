"""生命周期与发布端点（段8）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import lifecycle_service
from app.infrastructure.repositories import lifecycle_repo
from app.schemas.review import LifecycleData, LifecycleUpsert

router = APIRouter(prefix="/lifecycle", tags=["lifecycle"])


class PublishBody(BaseModel):
    targetType: str
    targetId: int
    note: str | None = None


def _ldto(r: dict) -> dict:
    return LifecycleData(
        targetType=r["target_type"], targetId=r["target_id"],
        knowledgeStatus=r["knowledge_status"], relationType=r.get("relation_type"),
        relatedId=r.get("related_id"), effectiveFrom=r.get("effective_from"),
        effectiveTo=r.get("effective_to"), publishedAt=r.get("published_at"),
        metaJson=r.get("meta_json") or "{}",
    ).model_dump(by_alias=True)


@router.put("")
def upsert_lifecycle(
    body: LifecycleUpsert,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    row = lifecycle_service.upsert(
        db, target_type=body.targetType, target_id=body.targetId,
        status=body.knowledgeStatus, relation_type=body.relationType,
        related_id=body.relatedId, effective_from=body.effectiveFrom,
        effective_to=body.effectiveTo, user_id=user.id, user_name=user.username,
    )
    db.commit()
    return ok(_ldto(row))


@router.get("")
def get_lifecycle(
    targetType: str = Query(...), targetId: int = Query(...),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    row = lifecycle_repo.get(db, targetType, targetId)
    if not row:
        from app.core.errors import NotFoundError
        raise NotFoundError("生命周期记录不存在")
    return ok(_ldto(row))


@router.post("/publish")
def publish(
    body: PublishBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    row = lifecycle_service.publish(
        db, target_type=body.targetType, target_id=body.targetId,
        publisher_clearance=user.max_clearance, user_id=user.id,
        user_name=user.username, note=body.note,
    )
    db.commit()
    return ok(_ldto(row))

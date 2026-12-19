"""术语对齐端点（段4）：分析、列表、裁决。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.config import get_settings
from app.core.errors import BadRequestError, ok
from app.db.session import get_db
from app.domain.clearance import CLEARANCE_LABELS
from app.domain.services import alignment_service
from app.infrastructure.repositories import alignment_repo
from app.schemas.alignment import AlignmentItem, AlignmentPage

router = APIRouter(prefix="/documents", tags=["alignment"])
decision_router = APIRouter(prefix="/term-alignment", tags=["alignment"])
_settings = get_settings()


class DecisionBody(BaseModel):
    decision: str
    note: str | None = None


def _align_dto(row: dict) -> dict:
    return AlignmentItem(
        id=row["id"], paraId=row.get("para_id"), pageNo=row.get("page_no"),
        surface=row["surface"], matchType=row["match_type"],
        targetTermId=row.get("target_term_id"), targetCanonical=row.get("target_canonical"),
        targetDefinition=row.get("target_definition"), targetLabelEn=row.get("target_label_en"),
        confidence=row.get("confidence"),
        needsReview=bool((row.get("confidence") or 0) < _settings.confidence_threshold),
        decision=row["decision"],
    ).model_dump(by_alias=True)


@router.post("/{document_id}/term-alignment/analyze")
def analyze_alignment(
    document_id: int,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    ip = request.client.host if request.client else None
    result = alignment_service.analyze(
        db, document_id=document_id, idempotency_key=idempotency_key,
        user_id=user.id, user_name=user.username,
    )
    return ok(result)


@router.get("/{document_id}/term-alignment")
def list_alignment(
    document_id: int,
    decision: str | None = None,
    match_type: str | None = None,
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    ver = alignment_repo.get_latest_confirmed_version(db, document_id)
    version_id = ver["id"] if ver else -1
    rows, total = alignment_repo.list_candidates(
        db, version_id, decision, match_type, limit, max(0, (page - 1) * limit)
    )
    dto = AlignmentPage(
        items=[_align_dto(r) for r in rows], total=total, page=page, limit=limit
    )
    return ok(dto.model_dump(by_alias=True))


@decision_router.post("/{candidate_id}/decision")
def decide_alignment(
    candidate_id: int,
    body: DecisionBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    # 兼容前端历史取值 accepted；领域服务统一使用 approved/rejected
    decision = {"accepted": "approved", "approved": "approved",
                "rejected": "rejected"}.get(body.decision)
    if not decision:
        raise BadRequestError("decision 只能是 accepted/approved/rejected")
    updated = alignment_service.decide(
        db, candidate_id=candidate_id, decision=decision, note=body.note,
        user_id=user.id, user_name=user.username,
    )
    return ok(_align_dto(updated))

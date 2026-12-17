"""影响分析端点（M6）：闭包 + 视图投影影响面。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import impact_service
from app.schemas.subset import ImpactRequest

router = APIRouter(prefix="/impact", tags=["impact"])


@router.post("/analyze")
def analyze_impact(body: ImpactRequest,
                   db: Session = Depends(get_db),
                   user: CurrentUser = Depends(require_role_at_least("analyst"))):
    result = impact_service.analyze(
        db, target_type=body.targetType, target_id=body.targetId, depth=body.depth,
        max_clearance=user.max_clearance, created_by=user.id,
    )
    db.commit()
    return ok(result)

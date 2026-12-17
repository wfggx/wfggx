"""验收端点（M8）：八段进度与上线门禁 Go/No-Go。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import acceptance_service

router = APIRouter(prefix="/acceptance", tags=["acceptance"])


@router.get("/report")
def acceptance_report(db: Session = Depends(get_db),
                      _: CurrentUser = Depends(require_role_at_least("engineer"))):
    return ok(acceptance_service.report(db))


@router.get("/stages")
def stage_progress(db: Session = Depends(get_db),
                   _: CurrentUser = Depends(require_role_at_least("analyst"))):
    return ok(acceptance_service.eight_stages(db))

"""视角/视图端点（M4）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import view_service

router = APIRouter(tags=["view"])


class BlueprintBody(BaseModel):
    blueprint: dict
    status: str = "draft"


@router.get("/viewpoints")
def list_viewpoints(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    return ok(view_service.viewpoints(db))


@router.get("/views")
def list_views(
    viewpointId: int | None = None, coverage: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    return ok(view_service.views(db, viewpointId, coverage))


@router.get("/views/{view_code}/rows")
def get_view_rows(
    view_code: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    return ok(view_service.view_rows(db, view_code, user.max_clearance))


@router.get("/views/{view_code}/blueprint")
def get_blueprint(
    view_code: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    return ok(view_service.get_blueprint(db, view_code))


@router.put("/views/{view_code}/blueprint")
def put_blueprint(
    view_code: str, body: BlueprintBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    result = view_service.put_blueprint(db, view_code, body.blueprint, body.status)
    db.commit()
    return ok(result)

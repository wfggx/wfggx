"""运维端点（M7）：审计查询 / 指标树 / 备份管理。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import ops_service
from app.infrastructure.repositories import ops_repo

router = APIRouter(prefix="/ops", tags=["ops"])


@router.get("/audit")
def audit_log(
    page: int = Query(1, ge=1), limit: int = Query(50, ge=1, le=200),
    actor: str | None = None, action: str | None = None,
    resourceType: str | None = None,
    dateFrom: str | None = None, dateTo: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """审计查询：admin 可见全部；其它角色受自身密级过滤。"""
    effective_mc = 3 if user.role == "admin" else user.max_clearance
    return ok(ops_service.audit_query(
        db, max_clearance=effective_mc, page=page, limit=limit,
        actor=actor, action=action, resource_type=resourceType,
        date_from=dateFrom, date_to=dateTo,
    ))


@router.get("/metrics")
def metrics(db: Session = Depends(get_db),
            user: CurrentUser = Depends(require_role_at_least("analyst"))):
    return ok(ops_service.metrics(db, user.max_clearance))


@router.post("/metrics/snapshot")
def snapshot(db: Session = Depends(get_db),
             user: CurrentUser = Depends(require_role_at_least("engineer"))):
    result = ops_service.snapshot(db, "global", user.max_clearance)
    db.commit()
    return ok(result)


@router.get("/metrics/snapshots")
def snapshots(scope: str | None = None, limit: int = 20,
              db: Session = Depends(get_db),
              _: CurrentUser = Depends(require_role_at_least("analyst"))):
    items = ops_repo.list_snapshots(db, scope, limit)
    return ok({"items": items, "total": len(items)})


@router.post("/backup")
def backup_now(db: Session = Depends(get_db),
               _: CurrentUser = Depends(require_role_at_least("admin"))):
    return ok(ops_service.backup(db))


@router.get("/backups")
def backups(db: Session = Depends(get_db),
            _: CurrentUser = Depends(require_role_at_least("engineer"))):
    items = ops_service.list_backups()
    return ok({"items": items, "total": len(items)})

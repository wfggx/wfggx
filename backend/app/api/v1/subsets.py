"""裁剪包端点（M6）：预览 / 生成 / 列表 / 导出。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import subset_service
from app.schemas.subset import SubsetCreate, SubsetFilter

router = APIRouter(prefix="/subsets", tags=["subset"])


@router.post("/preview")
def preview_subset(body: SubsetFilter,
                   db: Session = Depends(get_db),
                   _: CurrentUser = Depends(require_role_at_least("analyst"))):
    return ok(subset_service.preview(db, body.model_dump()))


@router.post("")
def create_subset(body: SubsetCreate,
                  db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_role_at_least("engineer"))):
    data = body.model_dump()
    result = subset_service.create(
        db, name=data.get("name") or "未命名裁剪包",
        owner_id=user.id, user_name=user.username,
        filters=data, publish=bool(data.get("publish", False)),
    )
    db.commit()
    return ok(result)


@router.get("")
def list_subsets(db: Session = Depends(get_db),
                 user: CurrentUser = Depends(require_role_at_least("analyst"))):
    items = subset_service_export_list(db, user.max_clearance)
    # 统一为分页信封，与前端 Paged<Subset> 契约一致
    return ok({"items": items, "total": len(items)})


def subset_service_export_list(db: Session, max_clearance: int) -> list[dict]:
    from app.infrastructure.repositories import subset_repo
    return subset_repo.list_all(db, max_clearance)


@router.get("/{subset_id}/export")
def export_subset(subset_id: int,
                  maxClearance: int = Query(..., ge=0, le=3),
                  db: Session = Depends(get_db),
                  user: CurrentUser = Depends(require_role_at_least("analyst"))):
    manifest = subset_service.export(
        db, subset_id, recipient_clearance=maxClearance,
        user_id=user.id, user_name=user.username, creator_clearance=user.max_clearance,
    )
    db.commit()
    return ok(manifest)

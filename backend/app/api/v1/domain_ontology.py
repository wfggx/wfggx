"""任务领域本体 API：构建、任务树、任务详情与候选覆盖核对。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import domain_ontology_service as svc

router = APIRouter(prefix="/domain-ontology", tags=["domain-ontology"])


class CheckBody(BaseModel):
    model_config = {"populate_by_name": True}
    taskCode: str | None = Field(default=None, alias="taskCode")
    semanticRoles: list[str] = Field(default_factory=list, alias="semanticRoles")


@router.get("/stats")
def stats(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return ok(svc.stats(db))


@router.post("/rebuild")
def rebuild(db: Session = Depends(get_db),
            user: CurrentUser = Depends(require_role_at_least("engineer"))):
    return ok(svc.rebuild(db, user_id=user.id, user_name=user.username))


@router.get("/tasks")
def list_tasks(
    search: str | None = None,
    level: int | None = None,
    parentCode: str | None = None,
    page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return ok(svc.list_tasks(db, search=search, level=level,
                             parent_code=parentCode, page=page, limit=min(max(1, limit), 200)))


@router.get("/tasks/{code}")
def task_detail(code: str, db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user)):
    return ok(svc.task_detail(db, code))


@router.post("/check")
def check(body: CheckBody, db: Session = Depends(get_db),
          user: CurrentUser = Depends(get_current_user)):
    return ok(svc.check_candidate(db, task_code=body.taskCode, semantic_roles=body.semanticRoles))

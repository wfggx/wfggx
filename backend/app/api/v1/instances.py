"""实例与四维归属端点（M4）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import instance_service, instance_dedup_service

router = APIRouter(prefix="/instances", tags=["instance"])


class InstancePatch(BaseModel):
    nodeLinks: list[int] | None = None
    views: list[str] | None = None
    domains: list[str] | None = None
    tasks: list[str] | None = None
    classification: int | None = None
    label: str | None = None
    labelEn: str | None = None


class DedupDecision(BaseModel):
    decision: str


@router.get("/duplicates")
def list_duplicates(
    status: str | None = None, page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    return ok(instance_dedup_service.list_candidates(db, status=status, page=page, limit=limit))


@router.post("/duplicates/scan")
def scan_duplicates(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(instance_dedup_service.scan(db, max_clearance=user.max_clearance, user_id=user.id))


@router.post("/duplicates/{candidate_id}/decide")
def decide_duplicate(
    candidate_id: int, body: DedupDecision,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(instance_dedup_service.decide(db, candidate_id, decision=body.decision,
                                            user_id=user.id, user_name=user.username))


@router.get("")
def search_instances(
    viewCode: str | None = None, nodeId: int | None = None,
    domainGroup: str | None = None, taskCode: str | None = None,
    q: str | None = None, reviewStatus: str | None = None,
    lifecycleState: str | None = None,
    documentId: int | None = None, versionId: int | None = None,
    page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    result = instance_service.search(
        db, max_clearance=user.max_clearance, view_code=viewCode, node_id=nodeId,
        domain_group=domainGroup, task_code=taskCode, q=q,
        review_status=reviewStatus, lifecycle_state=lifecycleState,
        document_id=documentId, version_id=versionId,
        page=page, limit=limit,
    )
    return ok(result)


@router.get("/{instance_id}")
def get_instance(
    instance_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    return ok(instance_service.detail(db, instance_id, user.max_clearance))


@router.patch("/{instance_id}")
def patch_instance(
    instance_id: int, body: InstancePatch,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    result = instance_service.patch_dimensions(
        db, instance_id, user_id=user.id, user_name=user.username,
        max_clearance=user.max_clearance, node_links=body.nodeLinks,
        views=body.views, domains=body.domains, tasks=body.tasks,
        classification=body.classification, label=body.label, label_en=body.labelEn,
    )
    db.commit()
    return ok(result)


@router.get("/{instance_id}/evidence")
def get_evidence(
    instance_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    from app.core.errors import ForbiddenError, NotFoundError
    from app.infrastructure.repositories import instance_repo
    inst = instance_repo.get_instance(db, instance_id)
    if not inst:
        raise NotFoundError("实例不存在")
    if inst["classification"] > user.max_clearance:
        raise ForbiddenError("无权限")
    rows = instance_repo.evidence_chain(db, instance_id)
    items = [{
        "id": r["id"], "paragraphId": r["paragraph_id"], "quote": r["quote"],
        "pageNo": r["page_no"], "charStart": r["char_start"], "charEnd": r["char_end"],
        "sourceHash": r.get("source_hash"),
    } for r in rows]
    # 统一为分页信封，与前端 Paged 契约及站内其余列表端点一致
    return ok({"items": items, "total": len(items)})

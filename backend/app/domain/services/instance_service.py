"""实例服务（M4）：四维归属查询、详情、人工校正（写审计）。

四维：本体节点（nodeLinks）/ 证据（evidence）/ 视图（views）/ 领域任务（domains+tasks）。
无值维在 DTO 中以空数组呈现，前端标"待定"。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.domain.services import audit_service
from app.infrastructure.repositories import instance_repo, lifecycle_repo


def detail(db: Session, iid: int, max_clearance: int) -> dict:
    """实例详情（四维归属 + 生命周期 + 密级过滤）。"""
    inst = instance_repo.get_instance(db, iid)
    if not inst:
        raise NotFoundError("实例不存在")
    if inst["classification"] > max_clearance:
        raise ForbiddenError("无权限")
    dims = instance_repo.get_dimensions(db, iid)
    lc = lifecycle_repo.get(db, "instance", iid)
    return {
        "id": inst["id"],
        "label": inst["label"],
        "labelEn": inst.get("label_en"),
        "ontologyNodeId": inst["ontology_node_id"],
        "layer": inst["layer"],
        "sourceChannel": inst["source_channel"],
        "confidence": inst["confidence"],
        "reviewStatus": inst["review_status"],
        "classification": inst["classification"],
        "lifecycleState": inst["lifecycle_state"],
        "versionId": inst["version_id"],
        "resultId": inst["result_id"],
        **dims,
        "lifecycle": (lc or {}).get("knowledge_status"),
        "publishedAt": (lc or {}).get("published_at"),
    }


def search(db: Session, *, max_clearance: int, view_code: str | None,
           node_id: int | None, domain_group: str | None, task_code: str | None,
           q: str | None, review_status: str | None, lifecycle_state: str | None,
           document_id: int | None = None, version_id: int | None = None,
           page: int, limit: int) -> dict:
    rows, total = instance_repo.search(
        db, max_clearance=max_clearance, view_code=view_code, node_id=node_id,
        domain_group=domain_group, task_code=task_code, q=q,
        review_status=review_status, lifecycle_state=lifecycle_state,
        document_id=document_id, version_id=version_id,
        limit=limit, offset=max(0, (page - 1) * limit),
    )
    return {
        "items": [{
            "id": r["id"], "label": r["label"], "labelEn": r.get("label_en"),
            "ontologyNodeId": r["ontology_node_id"], "layer": r["layer"],
            "sourceChannel": r["source_channel"], "confidence": r["confidence"],
            "reviewStatus": r["review_status"], "classification": r["classification"],
            "lifecycleState": r["lifecycle_state"],
            "documentId": r.get("document_id"), "documentTitle": r.get("document_title"),
        } for r in rows],
        "total": total, "page": page, "limit": limit,
    }


def patch_dimensions(db: Session, iid: int, *, user_id: int, user_name: str,
                     max_clearance: int, node_links: list[int] | None,
                     views: list[str] | None, domains: list[str] | None,
                     tasks: list[str] | None, classification: int | None,
                     label: str | None = None, label_en: str | None = None) -> dict:
    """人工覆盖四维归属（写审计 + 密级守卫）。"""
    inst = instance_repo.get_instance(db, iid)
    if not inst:
        raise NotFoundError("实例不存在")
    if inst["classification"] > max_clearance:
        raise ForbiddenError("无权限")
    if classification is not None and classification > max_clearance:
        raise ForbiddenError("无权限提升密级")
    before = instance_repo.get_dimensions(db, iid)
    before["classification"] = inst["classification"]
    if label is not None and not any("\u4e00" <= ch <= "\u9fff" for ch in label):
        from app.core.errors import BadRequestError
        raise BadRequestError("实例主名称必须使用中文，英文名请填写在英文名称字段")
    before["label"] = inst["label"]
    before["labelEn"] = inst.get("label_en")
    instance_repo.patch_dimensions(
        db, iid, node_links=node_links, views=views, domains=domains,
        tasks=tasks, classification=classification, label=label, label_en=label_en,
    )
    after = instance_repo.get_dimensions(db, iid)
    after["classification"] = classification if classification is not None else inst["classification"]
    updated_inst = instance_repo.get_instance(db, iid) or inst
    after["label"] = updated_inst["label"]
    after["labelEn"] = updated_inst.get("label_en")
    audit_service.record(db, user_id, user_name, "instance_patch", "instance",
                         resource_id=str(iid), before=before, after=after)
    return detail(db, iid, max_clearance)

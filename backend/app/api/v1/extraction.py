"""要素抽取端点：创建任务、查状态、候选列表、闸门统计。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import extraction_service
from app.infrastructure.repositories import extraction_repo
from app.schemas.capabilities import ToInstancesBody
from app.schemas.extraction import ExtractionJobData, ExtractionJobRequest, ResultItem, ResultPage

router = APIRouter(prefix="/extraction", tags=["extraction"])


def _job_dto(row: dict) -> dict:
    params = json.loads(row.get("params_json") or "{}")
    return ExtractionJobData(
        id=row["id"], documentId=row["document_id"], versionId=row["version_id"],
        status=row["status"], channelUsed=row.get("channel_used"),
        degradedFrom=json.loads(row.get("degraded_from_json") or "[]"),
        progress=json.loads(row.get("progress_json") or "{}"),
        error=json.loads(row["error_json"]) if row.get("error_json") else None,
        ontologyScope=({**(params.get("ontologyScope") or {}),
                        "basis": params.get("basis", "domain_ontology"),
                        "anchorCount": params.get("anchorCount", 0)}
                       if params.get("basis") == "domain_ontology" else params.get("ontologyScope")),
    ).model_dump(by_alias=True)


@router.post("/jobs", status_code=202)
def create_job(
    body: ExtractionJobRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    job = extraction_service.create_job(
        db, document_id=body.document_id, version_id=body.version_id,
        idempotency_key=idempotency_key, user_id=user.id, user_name=user.username,
        ontology_scope=body.ontology_scope,
    )
    return ok(_job_dto(job))


@router.post("/jobs/{job_id}/to-instances")
def results_to_instances(
    job_id: int,
    body: ToInstancesBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """把依据领域本体抽取的合规候选提升为知识实例（带证据、归属与生命周期）。"""
    return ok(extraction_service.save_extraction_results_to_instances(
        db, job_id=job_id, result_ids=body.result_ids, all_results=body.all,
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,
    ))


@router.get("/jobs/{job_id}")
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    job = extraction_repo.get_job(db, job_id)
    if not job:
        from app.core.errors import NotFoundError
        raise NotFoundError("任务不存在")
    return ok(_job_dto(job))


@router.get("/jobs/{job_id}/results")
def list_results(
    job_id: int,
    conforms: int | None = Query(default=None, ge=0, le=1),
    review_status: str | None = None,
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    job = extraction_repo.get_job(db, job_id)
    if not job:
        from app.core.errors import NotFoundError
        raise NotFoundError("任务不存在")
    rows, total = extraction_repo.list_results(
        db, job_id, conforms, review_status, limit, max(0, (page - 1) * limit)
    )
    conforms_count = db.execute(
        text("SELECT COUNT(*) FROM extraction_result WHERE job_id=:j AND conforms=1"),
        {"j": job_id},
    ).scalar_one()
    items = []
    for r in rows:
        payload = json.loads(r.get("payload_json") or "{}")
        items.append(ResultItem(
            id=r["id"], paraId=r.get("para_id"), pageNo=r.get("page_no"),
            sourceChannel=r["source_channel"], provider=r.get("provider"),
            confidence=r.get("confidence"), conforms=bool(r["conforms"]),
            violations=json.loads(r.get("violations_json") or "[]"),
            reviewStatus=r["review_status"], payload=payload,
            evidence=payload.get("evidence"),
        ).model_dump(by_alias=True))
    dto = ResultPage(items=items, total=total, page=page, limit=limit, conformsCount=conforms_count)
    return ok(dto.model_dump(by_alias=True))

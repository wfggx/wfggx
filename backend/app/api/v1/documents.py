"""文档端点：导入、列表、详情、画像、解析（灌数段 1-3）。"""
from __future__ import annotations

import json

from pathlib import Path

from fastapi import APIRouter, Depends, Form, Header, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_role_at_least
from app.core.errors import NotFoundError, ok
from app.db.session import get_db
from app.domain.clearance import CLEARANCE_LABELS
from app.domain.services import audit_service, document_service, document_relation_service
from app.infrastructure.repositories import document_repo
from app.schemas.document import DocumentData, ImportResult, ParseResult, ProfileUpsert

router = APIRouter(prefix="/documents", tags=["document"])


class RelationBody(BaseModel):
    targetId: int
    relationType: str
    note: str | None = None


def _source_fmt(row: dict) -> str:
    """从原始文件路径推断真实格式（docx/xlsx 抽取后以 txt 形态落库）。"""
    sp = row.get("source_path")
    if sp:
        ext = Path(sp).suffix.lower().lstrip(".")
        if ext in {"docx", "xlsx", "pdf", "txt"}:
            return ext
    return row["fmt"]


def _doc_dto(row: dict) -> dict:
    return DocumentData(
        id=row["id"], title=row["title"], docNo=row.get("doc_no"),
        classification=row["classification"],
        classificationLabel=CLEARANCE_LABELS.get(row["classification"], ""),
        fmt=_source_fmt(row), pageCount=row.get("page_count"),
        versionId=row.get("version_id"), translationCount=row.get("translation_count", 0),
        createdAt=row["created_at"],
    ).model_dump(by_alias=True)


def _profile_dto(row: dict) -> dict:
    return {
        "versionId": row["version_id"],
        "docNo": row.get("doc_no"), "revisionNo": row.get("revision_no"),
        "issuingOrg": row.get("issuing_org"), "effectiveFrom": row.get("effective_from"),
        "effectiveTo": row.get("effective_to"),
        "domainTags": json.loads(row.get("domain_tags_json") or "[]"),
        "businessTypes": json.loads(row.get("business_types_json") or "[]"),
        "levelTags": json.loads(row.get("level_tags_json") or "[]"),
        "classification": row["classification"],
        "profileStatus": row["profile_status"],
        "meta": json.loads(row.get("meta_json") or "{}"),
    }


@router.post("")
async def import_document(
    request: Request,
    file: UploadFile,
    classification: int = Form(...),
    title: str | None = Form(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    content = await file.read()
    ip = request.client.host if request.client else None
    result = document_service.import_document(
        db, filename=file.filename or "upload.txt", content=content, title=title,
        classification=classification, idempotency_key=idempotency_key,
        user_id=user.id, user_name=user.username, ip=ip,
    )
    return ok(ImportResult(**result).model_dump(by_alias=True))


@router.get("")
def list_documents(
    page: int = 1, limit: int = 20, q: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    limit = min(max(limit, 1), 100)
    rows, total = document_repo.list_documents(
        db, user.max_clearance, limit, (page - 1) * limit, q=(q or "").strip() or None
    )
    return ok({"items": [_doc_dto(r) for r in rows], "total": total, "page": page, "limit": limit})


@router.get("/{document_id}")
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    row = document_repo.get_document(db, document_id, user.max_clearance)
    if not row:
        raise NotFoundError("文档不存在")
    return ok(_doc_dto(row))


@router.get("/{document_id}/relations")
def list_document_relations(
    document_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("analyst")),
):
    return ok(document_relation_service.list_relations(
        db, document_id=document_id, max_clearance=user.max_clearance))


@router.post("/{document_id}/relations")
def add_document_relation(
    document_id: int, body: RelationBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(document_relation_service.add_relation(
        db, source_id=document_id, target_id=body.targetId, relation_type=body.relationType,
        note=body.note, user_id=user.id, user_name=user.username,
        max_clearance=user.max_clearance))


@router.delete("/{document_id}/relations/{relation_id}")
def delete_document_relation(
    document_id: int, relation_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    document_relation_service.delete_relation(
        db, relation_id=relation_id, user_id=user.id, user_name=user.username,
        max_clearance=user.max_clearance)
    return ok({"deleted": True})


@router.post("/{document_id}/delete-impact")
def delete_impact(
    document_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """删除前影响评估：文档不存在时返回 404。"""
    doc = document_repo.get_document(db, document_id, user.max_clearance)
    if not doc:
        raise NotFoundError("文档不存在")
    return ok({"title": doc["title"], **document_repo.count_impact(db, document_id)})


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """软删文档：保留版本/段落/已沉淀实例，仅从列表隐藏并写审计。"""
    doc = document_repo.get_document(db, document_id, user.max_clearance)
    if not doc:
        raise NotFoundError("文档不存在")
    impact = document_repo.count_impact(db, document_id)
    if not document_repo.soft_delete(db, document_id):
        raise NotFoundError("文档不存在或已删除")
    audit_service.record(
        db, user.id, user.username, "document_delete", "document",
        resource_id=str(document_id), before={"title": doc["title"]},
        after={"deleted": True, "impact": impact}, clearance=doc["classification"],
    )
    db.commit()
    return ok({"id": document_id, "deleted": True, "impact": impact})


@router.get("/{document_id}/profile")
def get_profile(
    document_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    doc = document_repo.get_document(db, document_id, user.max_clearance)
    if not doc:
        raise NotFoundError("文档不存在")
    ver = db.execute(
        text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),
        {"d": document_id},
    ).first()
    if not ver:
        raise NotFoundError("版本不存在")
    row = document_repo.get_profile(db, ver[0])
    if not row:
        return ok(None)
    return ok(_profile_dto(row))


@router.put("/{document_id}/profile")
def upsert_profile(
    document_id: int,
    payload: ProfileUpsert,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    doc = document_repo.get_document(db, document_id, user.max_clearance)
    if not doc:
        raise NotFoundError("文档不存在")
    ver = db.execute(
        text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),
        {"d": document_id},
    ).first()
    if not ver:
        raise NotFoundError("版本不存在")
    data = {
        "doc_no": payload.doc_no, "revision_no": payload.revision_no,
        "issuing_org": payload.issuing_org, "effective_from": payload.effective_from,
        "effective_to": payload.effective_to, "domain_tags": payload.domain_tags,
        "business_types": payload.business_types, "level_tags": payload.level_tags,
        "classification": payload.classification,
    }
    row = document_service.upsert_profile(
        db, version_id=ver[0], data=data, confirm=payload.confirm,
        user_id=user.id, user_name=user.username,
    )
    return ok(_profile_dto(row))


@router.post("/{document_id}/structure/parse")
def parse_structure(
    document_id: int,
    version_id: int = Form(...),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    result = document_service.parse_structure(
        db, document_id=document_id, version_id=version_id,
        idempotency_key=idempotency_key, user_id=user.id, user_name=user.username,
    )
    return ok(ParseResult(**result).model_dump(by_alias=True))


@router.get("/{document_id}/paragraphs")
def list_paragraphs(
    document_id: int,
    page: int = 1, limit: int = 50, page_no: int | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    doc = document_repo.get_document(db, document_id, user.max_clearance)
    if not doc:
        raise NotFoundError("文档不存在")
    ver = db.execute(
        text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),
        {"d": document_id},
    ).first()
    rows, total = document_repo.list_paragraphs(
        db, ver[0], page_no, limit, (page - 1) * limit
    )
    items = [
        {"paraId": r["id"], "paraIndex": r["para_index"], "pageNo": r["page_no"],
         "text": r["text"], "charStart": r["char_start"], "charEnd": r["char_end"]}
        for r in rows
    ]
    return ok({"items": items, "total": total, "page": page, "limit": limit})

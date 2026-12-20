"""统一数据来源（provenance）接口。

任一知识对象（实例/本体/术语）的多维来源，单一入口，前端复用渲染。
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import provenance_service

router = APIRouter(prefix="/provenance", tags=["provenance"])


@router.get("/instances/{target_id}")
def instance_sources(target_id: int, db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    return ok(provenance_service.instance_sources(db, target_id, user.max_clearance))


@router.get("/ontology/{target_id}")
def ontology_sources(target_id: int, db: Session = Depends(get_db),
                     user: CurrentUser = Depends(get_current_user)):
    return ok(provenance_service.ontology_sources(db, target_id, user.max_clearance))


@router.get("/terms/{target_id}")
def term_sources(target_id: int, db: Session = Depends(get_db),
                 user: CurrentUser = Depends(get_current_user)):
    return ok(provenance_service.term_sources(db, target_id, user.max_clearance))

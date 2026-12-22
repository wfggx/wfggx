"""本体图谱结构 API：基础本体（L0）与领域本体（L1）真实结构查看。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import dm2_foundation_service, ontology_graph_service as svc

router = APIRouter(prefix="/ontology-graph", tags=["ontology-graph"])


@router.get("/foundation")
def foundation(
    relationCode: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return ok(svc.foundation_graph(db, relation_code=relationCode))


@router.get("/foundation/verify")
def verify(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return ok(dm2_foundation_service.verify(db))


@router.get("/facets")
def facets(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return ok(svc.facets(db))


@router.get("/domain")
def domain(
    elementType: str | None = None,
    dataGroup: str | None = None,
    domain: str | None = None,
    layer: str | None = None,
    relationCode: str | None = None,
    search: str | None = None,
    limit: int = Query(180, ge=1, le=800),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return ok(svc.domain_graph(
        db, element_types=elementType, data_groups=dataGroup, domains=domain,
        layers=layer, relation_code=relationCode, search=search, limit=limit,
    ))

"""内部标准术语集 API：六类要素、DM2 关系契约与本体构建状态。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import standard_terminology_service as svc

router = APIRouter(prefix="/standard-terminology", tags=["standard-terminology"])


@router.get("/stats")
def stats(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return ok(svc.stats(db))


@router.get("/terms")
def list_terms(
    elementType: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    where, params = ["1=1"], {}
    if elementType:
        where.append("s.element_type=:et")
        params["et"] = elementType
    if search:
        where.append("(s.canonical_zh LIKE :q OR s.canonical_en LIKE :q "
                     "OR s.term_code LIKE :q OR EXISTS (SELECT 1 FROM standard_term_alias a "
                     "WHERE a.term_id=s.id AND a.alias LIKE :q))")
        params["q"] = f"%{search}%"
    wsql = " AND ".join(where)
    total = int(db.execute(text(f"SELECT COUNT(*) FROM standard_term s WHERE {wsql}"), params).scalar_one())
    rows = db.execute(text(
        f"SELECT s.*, (SELECT ontology_node_id FROM term_ontology_link l "
        f"JOIN term t ON t.id=l.term_id WHERE t.standard_term_code=s.term_code LIMIT 1) AS node_id "
        f"FROM standard_term s WHERE {wsql} ORDER BY s.element_type, s.id "
        f"LIMIT :lim OFFSET :off"
    ), {**params, "lim": limit, "off": (page - 1) * limit}).mappings().all()
    items = []
    for r in rows:
        d = dict(r)
        aliases = [dict(a) for a in db.execute(
            text("SELECT alias,language,alias_type FROM standard_term_alias WHERE term_id=:t"),
            {"t": d["id"]},
        ).mappings().all()]
        d["aliases"] = aliases
        items.append(d)
    return ok({"items": items, "total": total, "page": page, "limit": limit})


@router.get("/relations")
def relations(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    return ok({"items": svc.dm2_contract(), "total": len(svc.dm2_contract())})


@router.post("/rebuild")
def rebuild(db: Session = Depends(get_db),
            user: CurrentUser = Depends(require_role_at_least("engineer"))):
    return ok(svc.ensure_built(db, user_id=user.id, user_name=user.username))

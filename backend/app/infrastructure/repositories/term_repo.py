"""术语与领域本体仓储：术语 CRUD / 本体节点 / 确认冻结 / 抽取结果采纳。"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.repositories.repo_common import _now


def list_terms(db: Session, search: str | None, language: str | None,
               limit: int, offset: int, max_clearance: int,
               workflow_status: str | None = None) -> tuple[list[dict], int]:
    where = "deleted_at IS NULL AND classification <= :mc"
    params: dict[str, Any] = {"mc": max_clearance}
    if search:
        where += " AND (canonical LIKE :s OR id IN (SELECT term_id FROM term_alt_label WHERE label LIKE :s))"
        params["s"] = f"%{search}%"
    if language:
        where += " AND language=:lang"
        params["lang"] = language
    if workflow_status:
        where += " AND workflow_status=:ws"
        params["ws"] = workflow_status
    total = db.execute(text(f"SELECT COUNT(*) FROM term WHERE {where}"), params).scalar_one()
    rows = db.execute(
        text(f"SELECT * FROM term WHERE {where} ORDER BY id LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    items = []
    for r in rows:
        t = dict(r)
        alts = [x[0] for x in db.execute(
            text("SELECT label FROM term_alt_label WHERE term_id=:t"), {"t": t["id"]}
        ).all()]
        linked = [x[0] for x in db.execute(
            text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t"), {"t": t["id"]}
        ).all()]
        items.append({
            "id": t["id"], "canonical": t["canonical"], "language": t["language"],
            "labelEn": t.get("label_en"), "workflowStatus": t.get("workflow_status") or "confirmed",
            "definition": t.get("definition"), "domain": t.get("domain"),
            "source": t["source"], "classification": t["classification"],
            "alts": alts, "ontologyNodeIds": linked,
        })
    return items, total


def create_term(db: Session, *, canonical: str, language: str, definition: str | None,
                domain: str | None, classification: int, alts: list[str], user_id: int,
                label_en: str | None = None, workflow_status: str = "confirmed",
                source: str = "user") -> int:
    now = _now()
    existing = db.execute(
        text("SELECT id FROM term WHERE canonical=:c AND language=:l AND deleted_at IS NULL"),
        {"c": canonical, "l": language},
    ).first()
    if existing:
        tid = int(existing[0])
    else:
        r = db.execute(
            text("INSERT INTO term(source,canonical,language,label_en,workflow_status,"
                 "definition,domain,classification,created_at,updated_at) "
                 "VALUES(:src,:c,:l,:le,:ws,:df,:dm,:cl,:ca,:ua)"),
            {"src": source, "c": canonical, "l": language, "le": label_en,
             "ws": workflow_status, "df": definition, "dm": domain,
             "cl": classification, "ca": now, "ua": now},
        )
        tid = r.lastrowid
    for alt in alts:
        db.execute(
            text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "
                 "VALUES(:t,:a,'alias',:l)"),
            {"t": tid, "a": alt, "l": language},
        )
    return int(tid)


def link_term_ontology(db: Session, term_id: int, node_id: int, user_id: int) -> bool:
    before = db.execute(
        text("SELECT COUNT(*) FROM term_ontology_link WHERE term_id=:t AND ontology_node_id=:n"),
        {"t": term_id, "n": node_id},
    ).scalar_one()
    db.execute(
        text("INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,created_by,"
             "created_at) VALUES(:t,:n,'realizes',:u,:ca)"),
        {"t": term_id, "n": node_id, "u": user_id, "ca": _now()},
    )
    return before == 0


def list_ontology_nodes(db: Session, layer: str | None, search: str | None,
                        limit: int, offset: int) -> tuple[list[dict], int]:
    where, params = "1=1", {}
    if layer:
        where += " AND layer=:l"; params["l"] = layer
    if search:
        where += " AND (label_zh LIKE :s OR label_en LIKE :s OR code LIKE :s)"
        params["s"] = f"%{search}%"
    total = db.execute(text(f"SELECT COUNT(*) FROM ontology_node WHERE {where}"), params).scalar_one()
    rows = db.execute(
        text(f"SELECT * FROM ontology_node WHERE {where} ORDER BY layer, id LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total


def ensure_ontology_node_for_term(db: Session, term_id: int, user_id: int) -> int | None:
    """为术语创建/复用 L1 领域本体节点，并回填 term_ontology_link。返回 node_id。"""
    term = db.execute(text("SELECT * FROM term WHERE id=:t"), {"t": term_id}).mappings().first()
    if not term:
        return None
    existing = db.execute(
        text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t LIMIT 1"), {"t": term_id}
    ).first()
    if existing:
        return int(existing[0])
    iri = f"kg:L1/term/{term_id}"
    row = db.execute(text("SELECT id FROM ontology_node WHERE iri=:i"), {"i": iri}).first()
    if row:
        node_id = int(row[0])
    else:
        from app.domain.services import label_service

        label_zh = label_service.zh_label(term["canonical"])
        label_en = (term.get("label_en") or "").strip() or (
            term["canonical"] if not label_service.has_zh(term["canonical"]) else None
        )
        frozen = 1 if (term.get("workflow_status") or "confirmed") == "confirmed" else 0
        r = db.execute(
            text("INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"
                 "semantic_role,definition,frozen,created_at) "
                 "VALUES(:c,:i,:lz,:le,'L1',:dg,'SR-01',:df,:fz,:ca)"),
            {"c": f"L1-T{term_id:04d}", "i": iri, "lz": label_zh, "le": label_en,
             "dg": term.get("domain"), "df": term.get("definition"),
             "fz": frozen, "ca": _now()},
        )
        node_id = r.lastrowid
    link_term_ontology(db, term_id, node_id, user_id)
    return int(node_id)


def update_term(db: Session, term_id: int, *, canonical: str | None, label_en: str | None,
                definition: str | None, domain: str | None) -> dict:
    """人工编辑术语候选；已确认/已进本体的术语不允许改写。"""
    row = db.execute(text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL"),
                     {"t": term_id}).mappings().first()
    if not row:
        return {}
    updates: dict[str, Any] = {}
    if canonical is not None and canonical.strip():
        updates["canonical"] = canonical.strip()
        updates["language"] = "zh"
    if label_en is not None:
        updates["label_en"] = label_en.strip() or None
    if definition is not None:
        updates["definition"] = definition
    if domain is not None:
        updates["domain"] = domain
    if updates:
        updates["updated_at"] = _now()
        sets = ",".join(f"{k}=:{k}" for k in updates)
        db.execute(text(f"UPDATE term SET {sets} WHERE id=:id"), {**updates, "id": term_id})
    return dict(db.execute(text("SELECT * FROM term WHERE id=:t"), {"t": term_id}).mappings().first())


def confirm_term(db: Session, term_id: int, user_id: int) -> int | None:
    """确认候选并发布为冻结本体节点。"""
    db.execute(
        text("UPDATE term SET workflow_status='confirmed', confirmed_by=:u, "
             "confirmed_at=:c, updated_at=:c WHERE id=:t"),
        {"u": user_id, "c": _now(), "t": term_id},
    )
    node_id = ensure_ontology_node_for_term(db, term_id, user_id)
    if node_id:
        db.execute(text("UPDATE ontology_node SET frozen=1 WHERE id=:n"), {"n": node_id})
    return node_id


def adopt_results_to_terms(db: Session, result_ids: list[int], user_id: int) -> dict:
    created, skipped = 0, 0
    for rid in result_ids:
        r = db.execute(
            text("SELECT payload_json FROM extraction_result WHERE id=:r"), {"r": rid}
        ).mappings().first()
        if not r:
            skipped += 1
            continue
        from app.domain.services import label_service

        payload = json.loads(r["payload_json"] or "{}")
        label = (payload.get("label") or "").strip()
        if not label:
            skipped += 1
            continue
        label_en = (payload.get("labelEn") or "").strip() or (
            label if not label_service.has_zh(label) else None
        )
        label_zh = label_service.zh_label(label)
        lang = "zh"
        cls_row = db.execute(
            text("SELECT d.classification FROM extraction_result r "
                 "JOIN extraction_job j ON j.id=r.job_id "
                 "JOIN document_version dv ON dv.id=j.version_id "
                 "JOIN document d ON d.id=dv.document_id WHERE r.id=:r"), {"r": rid}
        ).first()
        classification = int(cls_row[0]) if cls_row else 0
        tid = create_term(
            db, canonical=label_zh, language=lang, label_en=label_en,
            workflow_status="candidate", source="extracted",
            definition=payload.get("definition"), domain=payload.get("data_group"),
            classification=classification, alts=[], user_id=user_id,
        )
        db.execute(
            text("INSERT OR IGNORE INTO extraction_term_adoption(result_id,term_id,adopted_by,created_at) "
                 "VALUES(:r,:t,:u,:ca)"),
            {"r": rid, "t": tid, "u": user_id, "ca": _now()},
        )
        created += 1
    return {"adopted": created, "skipped": skipped, "resultCount": len(result_ids)}

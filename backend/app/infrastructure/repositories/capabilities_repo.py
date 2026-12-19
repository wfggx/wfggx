"""能力扩展仓储：译文 / 文档属性 / 术语 / 本体 / 术语抽取 / 语义网。"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------- 文档管理属性 ----------------

_ATTR_FIELDS = {
    "title": "title", "doc_no": "doc_no", "revision_no": "revision_no",
    "issuing_org": "issuing_org", "effective_from": "effective_from",
    "effective_to": "effective_to", "language": "language",
    "classification": "classification",
}


def get_attributes(db: Session, document_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM document WHERE id=:id AND deleted_at IS NULL"), {"id": document_id}
    ).mappings().first()
    if not row:
        return None
    d = dict(row)
    ver = db.execute(
        text("SELECT id FROM document_version WHERE document_id=:d "
             "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}
    ).first()
    profile = None
    if ver:
        prow = db.execute(
            text("SELECT domain_tags_json,business_types_json,level_tags_json FROM doctrine_profile "
                 "WHERE version_id=:v"), {"v": ver[0]}
        ).mappings().first()
        if prow:
            profile = {
                "domainTags": json.loads(prow["domain_tags_json"] or "[]"),
                "businessTypes": json.loads(prow["business_types_json"] or "[]"),
                "levelTags": json.loads(prow["level_tags_json"] or "[]"),
            }
    return {
        "id": d["id"], "title": d["title"], "docNo": d.get("doc_no"),
        "revisionNo": d.get("revision_no"), "issuingOrg": d.get("issuing_org"),
        "effectiveFrom": d.get("effective_from"), "effectiveTo": d.get("effective_to"),
        "language": d.get("language"), "classification": d["classification"],
        "fmt": d["fmt"], "pageCount": d.get("page_count"),
        "versionId": ver[0] if ver else None,
        "tags": profile or {"domainTags": [], "businessTypes": [], "levelTags": []},
    }


def patch_attributes(db: Session, document_id: int, data: dict) -> dict | None:
    sets, params = [], {"id": document_id}
    for key, col in _ATTR_FIELDS.items():
        if key in data and data[key] is not None:
            sets.append(f"{col}=:{key}")
            params[key] = data[key]
    if sets:
        sets.append("updated_at=:ua")
        params["ua"] = _now()
        db.execute(text(f"UPDATE document SET {','.join(sets)} WHERE id=:id"), params)
    # 标签写回最新版本的 profile（若存在）
    tag_fields = {k: data[k] for k in ("domain_tags", "business_types", "level_tags") if k in data and data[k] is not None}
    if tag_fields:
        ver = db.execute(
            text("SELECT id FROM document_version WHERE document_id=:d "
                 "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}
        ).first()
        if ver:
            cols = {
                "domain_tags": "domain_tags_json", "business_types": "business_types_json",
                "level_tags": "level_tags_json",
            }
            tsets, tparams = [], {"v": ver[0]}
            for k, v in tag_fields.items():
                tsets.append(f"{cols[k]}=:{k}")
                tparams[k] = json.dumps(v, ensure_ascii=False)
            db.execute(
                text(f"UPDATE doctrine_profile SET {','.join(tsets)}, updated_at=:ua WHERE version_id=:v"),
                {**tparams, "ua": _now()},
            )
    return get_attributes(db, document_id)


# ---------------- 译文管理 ----------------

def list_translations(db: Session, document_id: int, target_lang: str | None,
                      limit: int, offset: int, max_clearance: int) -> tuple[list[dict], int]:
    where = "t.document_id=:d AND d.classification <= :mc"
    params: dict[str, Any] = {"d": document_id, "mc": max_clearance}
    if target_lang:
        where += " AND t.target_lang=:tl"
        params["tl"] = target_lang
    total = db.execute(
        text(f"SELECT COUNT(*) FROM translation t JOIN document d ON d.id=t.document_id WHERE {where}"),
        params,
    ).scalar_one()
    rows = db.execute(
        text(f"SELECT t.* FROM translation t JOIN document d ON d.id=t.document_id "
             f"WHERE {where} ORDER BY t.id LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [_translation_dto(dict(r)) for r in rows], total


def _translation_dto(t: dict) -> dict:
    return {
        "id": t["id"], "documentId": t["document_id"], "versionId": t.get("version_id"),
        "paraId": t.get("para_id"), "sourceLang": t["source_lang"],
        "targetLang": t["target_lang"], "sourceText": t["source_text"],
        "translatedText": t["translated_text"], "method": t["method"],
        "channel": t.get("channel") or "rule",
        "degradedFrom": json.loads(t.get("degraded_from") or "[]"),
        "model": t.get("model"),
        "confidence": t.get("confidence"), "status": t["status"],
        "createdAt": t["created_at"],
    }


def upsert_translation(db: Session, *, document_id: int, version_id: int | None,
                       para_id: int, source_lang: str, target_lang: str,
                       source_text: str, translated_text: str, method: str,
                       confidence: float | None, user_id: int,
                       channel: str = "rule", degraded_from: list | None = None,
                       model: str | None = None) -> int:
    now = _now()
    db.execute(
        text(
            "INSERT INTO translation(document_id,version_id,para_id,source_lang,target_lang,"
            "source_text,translated_text,method,confidence,status,created_by,created_at,updated_at,"
            "channel,degraded_from,model) "
            "VALUES(:d,:v,:p,:sl,:tl,:st,:tt,:m,:cf,'draft',:u,:ca,:ua,:ch,:df,:md) "
            "ON CONFLICT(version_id,para_id,target_lang) DO UPDATE SET "
            "translated_text=excluded.translated_text, source_text=excluded.source_text,"
            "method=excluded.method, confidence=excluded.confidence, updated_at=excluded.updated_at,"
            "channel=excluded.channel, degraded_from=excluded.degraded_from, model=excluded.model"
        ),
        {"d": document_id, "v": version_id, "p": para_id, "sl": source_lang,
         "tl": target_lang, "st": source_text, "tt": translated_text, "m": method,
         "cf": confidence, "u": user_id, "ca": now, "ua": now,
         "ch": channel, "df": json.dumps(degraded_from or [], ensure_ascii=False), "md": model},
    )
    row = db.execute(
        text("SELECT id FROM translation WHERE version_id=:v AND para_id=:p AND target_lang=:tl"),
        {"v": version_id, "p": para_id, "tl": target_lang},
    ).first()
    return int(row[0])


def update_translation(db: Session, document_id: int, translation_id: int,
                       translated_text: str, status: str | None) -> dict | None:
    sets = "translated_text=:t, updated_at=:ua"
    params: dict[str, Any] = {"t": translated_text, "ua": _now(), "id": translation_id, "d": document_id}
    if status:
        sets += ", status=:s"
        params["s"] = status
    db.execute(text(f"UPDATE translation SET {sets} WHERE id=:id AND document_id=:d"), params)
    row = db.execute(text("SELECT * FROM translation WHERE id=:id"), {"id": translation_id}).mappings().first()
    return _translation_dto(dict(row)) if row else None


def get_translation(db: Session, translation_id: int, max_clearance: int) -> dict | None:
    row = db.execute(
        text("SELECT t.* FROM translation t JOIN document d ON d.id=t.document_id "
             "WHERE t.id=:id AND d.classification <= :mc"),
        {"id": translation_id, "mc": max_clearance},
    ).mappings().first()
    return _translation_dto(dict(row)) if row else None


# ---------------- 术语 / 本体 ----------------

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


# ---------------- 抽取结果 → 术语 ----------------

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
        # 密级取来源文档（extraction_job → version → document），无则 0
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


# ---------------- 术语定向抽取 ----------------

def create_term_job(db: Session, *, document_id: int, version_id: int,
                    term_count: int, params: dict, user_id: int) -> int:
    r = db.execute(
        text("INSERT INTO term_extraction_job(document_id,version_id,status,term_count,"
             "params_json,created_by,created_at) VALUES(:d,:v,'running',:tc,:p,:u,:ca)"),
        {"d": document_id, "v": version_id, "tc": term_count,
         "p": json.dumps(params, ensure_ascii=False), "u": user_id, "ca": _now()},
    )
    return r.lastrowid


def set_term_job_extraction_id(db: Session, job_id: int, extraction_job_id: int,
                               params: dict) -> None:
    """回填术语任务关联的抽取 job id（结果容器），供结果查询/提升精确定位。"""
    db.execute(
        text("UPDATE term_extraction_job SET params_json=:p WHERE id=:id"),
        {"p": json.dumps({**params, "extractionJobId": extraction_job_id}, ensure_ascii=False),
         "id": job_id},
    )


def get_term_job_extraction_id(db: Session, job_id: int) -> int | None:
    row = db.execute(
        text("SELECT params_json FROM term_extraction_job WHERE id=:id"), {"id": job_id}
    ).first()
    if not row:
        return None
    try:
        params = json.loads(row[0] or "{}")
    except (ValueError, TypeError):
        return None
    val = params.get("extractionJobId")
    return int(val) if val else None


def finish_term_job(db: Session, job_id: int, *, candidate_count: int,
                    instance_count: int, status: str = "done") -> None:
    db.execute(
        text("UPDATE term_extraction_job SET status=:s, candidate_count=:c, instance_count=:i, "
             "finished_at=:f WHERE id=:id"),
        {"s": status, "c": candidate_count, "i": instance_count, "f": _now(), "id": job_id},
    )


def get_term_job(db: Session, job_id: int) -> dict | None:
    row = db.execute(text("SELECT * FROM term_extraction_job WHERE id=:id"), {"id": job_id}).mappings().first()
    if not row:
        return None
    d = dict(row)
    return {
        "id": d["id"], "documentId": d["document_id"], "versionId": d["version_id"],
        "status": d["status"], "termCount": d["term_count"],
        "candidateCount": d["candidate_count"], "instanceCount": d["instance_count"],
        "createdAt": d["created_at"], "finishedAt": d.get("finished_at"),
    }


def list_term_results(db: Session, job_id: int) -> list[dict]:
    rows = db.execute(
        text("SELECT r.*, p.text AS para_text, p.page_no AS page_no, "
             "(SELECT COUNT(*) FROM evidence e WHERE e.result_id=r.id) AS ev_count "
             "FROM extraction_result r LEFT JOIN paragraph p ON p.id=r.para_id "
             "WHERE r.job_id=:j ORDER BY r.id"),
        {"j": job_id},
    ).mappings().all()
    items = []
    for r in rows:
        d = dict(r)
        payload = json.loads(d["payload_json"] or "{}")
        items.append({
            "id": d["id"], "paraId": d.get("para_id"), "pageNo": d.get("page_no"),
            "label": payload.get("label"), "term": payload.get("term"),
            "sourceChannel": d["source_channel"], "provider": d.get("provider"),
            "confidence": d.get("confidence"), "conforms": bool(d["conforms"]),
            "reviewStatus": d["review_status"], "evidenceCount": d.get("ev_count", 0),
            "payload": payload,
        })
    return items


# ---------------- 全要素语义网（知识图谱） ----------------

def _build_domain_set(db: Session, domain: str | None) -> set[int] | None:
    """按领域组过滤时，返回可见 instance_id 集合（None = 不过滤）。"""
    if not domain:
        return None
    rows = db.execute(
        text("SELECT DISTINCT instance_id FROM instance_domain WHERE domain_group=:d"), {"d": domain}
    ).all()
    return {r[0] for r in rows}


def graph_data(db: Session, *, max_clearance: int, domain: str | None, view_code: str | None,
               layer: str | None, keyword: str | None, max_nodes: int,
               task_code: str | None = None, max_tasks: int = 120) -> dict:
    """返回全要素语义网：基础本体 + 任务领域本体 + 知识实例 + 术语，按业务领域边界裁剪。"""
    domain_ids = _build_domain_set(db, domain)
    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    # 0) 任务领域本体节点（ART 任务清单）：默认按层级展示前 max_tasks 个，可用任务码前缀裁剪
    task_where, task_params = ["1=1"], {}
    if task_code:
        task_where.append("t.task_code LIKE :tc"); task_params["tc"] = f"{task_code}%"
    if layer:
        task_where.append("t.level=:lv"); task_params["lv"] = int(layer[1:]) if layer.startswith("L") and layer[1:].isdigit() else -1
    if keyword:
        task_where.append("(t.title_zh LIKE :kw OR t.title_en LIKE :kw)"); task_params["kw"] = f"%{keyword}%"
    task_rows = db.execute(text(
        f"SELECT t.task_code,t.parent_code,t.level,t.title_zh,t.title_en,t.semantic_roles_json,"
        f"onl.id AS node_id FROM domain_ontology_task t "
        f"LEFT JOIN ontology_node onl ON onl.code='ART-'||t.task_code "
        f"WHERE {' AND '.join(task_where)} ORDER BY t.level,t.task_code LIMIT :lim"
    ), {**task_params, "lim": min(max(1, max_tasks), 500)}).mappings().all()
    task_ids: dict[str, int] = {}
    for r in task_rows:
        key = f"task:{r['task_code']}"
        if r.get("node_id"):
            task_ids[r["task_code"]] = int(r["node_id"])
        roles = []
        try:
            roles = json.loads(r.get("semantic_roles_json") or "[]")
        except (ValueError, TypeError):
            pass
        nodes[key] = {
            "id": key, "kind": "task", "refId": int(r["node_id"] or 0),
            "label": r["title_zh"] or r["title_en"], "labelEn": r["title_en"],
            "taskCode": r["task_code"], "parentCode": r["parent_code"],
            "layer": f"L{r['level']}", "dataGroup": "Task", "semanticRoles": roles,
        }
    # 0.1) 任务层级 + 任务→基础本体映射边（只取已展示任务）
    if task_ids:
        for code, parent in [(r["task_code"], r["parent_code"]) for r in task_rows]:
            if parent and parent in task_ids:
                edges.append({
                    "source": f"task:{parent}", "target": f"task:{code}",
                    "relation": "subtask_of", "type": "task_hierarchy",
                })

    # 1) 本体节点 + 本体边（含实现状态）
    onodes = db.execute(text("SELECT * FROM ontology_node")).mappings().all()
    for r in onodes:
        d = dict(r)
        key = f"o:{d['id']}"
        if key in nodes:  # 任务节点已由领域本体段加入，避免重复
            continue
        nodes[key] = {
            "id": key, "kind": "ontology", "refId": d["id"],
            "label": d.get("label_zh") or d.get("code") or "", "labelEn": d.get("label_en"),
            "layer": d["layer"], "dataGroup": d.get("data_group"),
            "semanticRole": d.get("semantic_role"), "frozen": bool(d.get("frozen")),
        }
    oedges = db.execute(
        text("SELECT source_id,target_id,relation_code,impl_status FROM ontology_edge "
             "WHERE relation_code NOT IN ('TASK_SUBTASK','TASK_FOUNDATION')")
    ).mappings().all()
    for e in oedges:
        edges.append({
            "source": f"o:{e['source_id']}", "target": f"o:{e['target_id']}",
            "relation": e["relation_code"], "type": "ontology",
            "implStatus": e["impl_status"],
        })

    # 1.1) 任务 → 基础本体映射边（必须在本体节点加载后构造）
    if task_ids:
        for r in db.execute(text(
            "SELECT n.code,e.source_id,e.target_id FROM ontology_edge e "
            "JOIN ontology_node n ON n.id=e.source_id WHERE e.relation_code='TASK_FOUNDATION'"
        )).all():
            src_code = (r[0] or "").replace("ART-", "")
            if src_code in task_ids and f"o:{r[2]}" in nodes:
                edges.append({
                    "source": f"task:{src_code}", "target": f"o:{r[2]}",
                    "relation": "maps_to_foundation", "type": "task_foundation",
                })

    # 2) 知识实例节点（密级过滤 + 领域/视图/关键词裁剪）
    where = ["i.classification <= :mc", "i.deleted_at IS NULL"]
    params: dict[str, Any] = {"mc": max_clearance}
    if view_code:
        where.append("i.id IN (SELECT instance_id FROM instance_view WHERE view_code=:vc)")
        params["vc"] = view_code
    if layer:
        where.append("i.layer=:ly"); params["ly"] = layer
    if keyword:
        where.append("i.label LIKE :kw"); params["kw"] = f"%{keyword}%"
    if task_code:
        where.append("i.id IN (SELECT instance_id FROM instance_task WHERE task_code LIKE :tc)")
        params["tc"] = f"{task_code}%"
    inst_rows = db.execute(
        text(f"SELECT i.* FROM instance i WHERE {' AND '.join(where)} ORDER BY i.id LIMIT :lim"),
        {**params, "lim": max_nodes},
    ).mappings().all()
    visible_inst = {r["id"] for r in inst_rows}
    if domain_ids is not None:
        visible_inst &= domain_ids
    for r in inst_rows:
        if r["id"] not in visible_inst:
            continue
        d = dict(r)
        key = f"i:{d['id']}"
        nodes[key] = {
            "id": key, "kind": "instance", "refId": d["id"], "label": d["label"],
            "layer": d.get("layer"), "sourceChannel": d["source_channel"],
            "confidence": d.get("confidence"), "lifecycleState": d.get("lifecycle_state"),
            "classification": d["classification"], "ontologyNodeId": d.get("ontology_node_id"),
        }

    # 3) 实例 → 本体节点挂载边
    for r in db.execute(text("SELECT instance_id, ontology_node_id FROM instance_node_link")).all():
        iid, nid = r[0], r[1]
        if iid in visible_inst and f"o:{nid}" in nodes:
            edges.append({
                "source": f"i:{iid}", "target": f"o:{nid}", "relation": "belongs_to",
                "type": "instance_ontology",
            })

    # 4) 主本体归属边
    for key, n in list(nodes.items()):
        if n.get("kind") == "instance" and n.get("ontologyNodeId"):
            tk = f"o:{n['ontologyNodeId']}"
            if tk in nodes:
                edges.append({
                    "source": key, "target": tk, "relation": "instance_of",
                    "type": "instance_ontology",
                })

    # 4.1) 实例 → 任务领域本体节点边
    for r in db.execute(text("SELECT instance_id,task_code FROM instance_task")).all():
        iid, code = r[0], r[1]
        if iid in visible_inst and f"task:{code}" in nodes:
            edges.append({
                "source": f"i:{iid}", "target": f"task:{code}",
                "relation": "instance_of_task", "type": "instance_task",
            })

    # 5) 术语节点（进入本体的术语）+ 术语 realizes 边
    for r in db.execute(
        text("SELECT t.id, t.canonical, t.domain, l.ontology_node_id "
             "FROM term_ontology_link l JOIN term t ON t.id=l.term_id "
             "WHERE t.deleted_at IS NULL")
    ).all():
        tid, canonical, dom, nid = r[0], r[1], r[2], r[3]
        tkey = f"t:{tid}"
        nodes[tkey] = {
            "id": tkey, "kind": "term", "refId": tid, "label": canonical,
            "domain": dom,
        }
        if f"o:{nid}" in nodes:
            edges.append({
                "source": tkey, "target": f"o:{nid}", "relation": "realizes",
                "type": "term_ontology",
            })

    # 领域视图清单（供裁剪）
    domains = [r[0] for r in db.execute(
        text("SELECT DISTINCT domain_group FROM instance_domain WHERE domain_group IS NOT NULL "
             "ORDER BY domain_group")
    ).all()]

    # 去重边
    seen, uniq = set(), []
    for e in edges:
        sig = (e["source"], e["target"], e["relation"], e["type"])
        if sig not in seen:
            seen.add(sig); uniq.append(e)

    return {
        "nodes": list(nodes.values()), "edges": uniq, "domains": domains,
        "stats": {
            "ontologyNodes": sum(1 for n in nodes.values() if n["kind"] == "ontology"),
            "domainTasks": sum(1 for n in nodes.values() if n["kind"] == "task"),
            "instances": sum(1 for n in nodes.values() if n["kind"] == "instance"),
            "terms": sum(1 for n in nodes.values() if n["kind"] == "term"),
            "edges": len(uniq),
        },
        "clipping": {"domain": domain, "viewCode": view_code, "layer": layer,
                     "keyword": keyword, "taskCode": task_code},
    }


def graph_subgraph(db: Session, *, node_key: str, hops: int,
                   relations: list[str] | None, max_clearance: int,
                   max_nodes: int = 600, max_tasks: int = 500) -> dict:
    """按起点、跳数和链路类型裁剪子图，用于图谱多样式展示。"""
    from collections import deque

    data = graph_data(db, max_clearance=max_clearance, domain=None, view_code=None,
                      layer=None, keyword=None, max_nodes=max_nodes,
                      task_code=None, max_tasks=max_tasks)
    nodes = {n["id"]: n for n in data["nodes"]}
    if node_key not in nodes:
        return {"nodes": [], "edges": [], "root": node_key, "hops": hops,
                "relations": relations or [], "stats": {"nodes": 0, "edges": 0}}
    allowed = set(relations or [])
    adj: dict[str, list[tuple[str, dict]]] = {}
    for e in data["edges"]:
        if allowed and e["type"] not in allowed and e["relation"] not in allowed:
            continue
        adj.setdefault(e["source"], []).append((e["target"], e))
        adj.setdefault(e["target"], []).append((e["source"], e))
    seen_nodes = {node_key}
    seen_edges: set[tuple] = set()
    queue = deque([(node_key, 0)])
    while queue:
        cur, depth = queue.popleft()
        if depth >= hops:
            continue
        for nxt, e in adj.get(cur, []):
            sig = (e["source"], e["target"], e["relation"], e["type"])
            if sig in seen_edges:
                continue
            seen_edges.add(sig)
            seen_nodes.add(nxt)
            if nxt not in nodes:
                continue
            if depth + 1 < hops:
                queue.append((nxt, depth + 1))
    return {
        "nodes": [nodes[k] for k in nodes if k in seen_nodes],
        "edges": [e for e in data["edges"]
                  if (e["source"], e["target"], e["relation"], e["type"]) in seen_edges],
        "root": node_key, "hops": hops, "relations": relations or [],
        "stats": {"nodes": len(seen_nodes), "edges": len(seen_edges)},
    }


def graph_neighbor(db: Session, kind: str, ref_id: int, max_clearance: int) -> dict:
    """单点邻居：返回节点详情 + 一跳邻居 + 证据链。"""
    prefixes = {"ontology": "o", "instance": "i", "term": "t", "task": "task"}
    p = prefixes.get(kind, kind[0])
    node_key = f"{p}:{ref_id}"
    detail: dict = {"kind": kind, "refId": ref_id}
    neighbor_ids: list[str] = []
    if kind == "task":
        # 任务节点 refId 即 ontology_node.id（ART-<code> 节点），任务码从节点反查
        row = db.execute(text(
            "SELECT t.task_code,t.parent_code,t.level,t.title_zh,t.title_en,t.semantic_roles_json,"
            "t.foundation_group,t.source_doc,t.source_page "
            "FROM domain_ontology_task t JOIN ontology_node n ON n.code='ART-'||t.task_code "
            "WHERE n.id=:id"
        ), {"id": ref_id}).mappings().first()
        if not row:
            # 兼容直接传任务码数字串以外的定位：尝试 task_code 等于 refId 文本
            row = db.execute(text(
                "SELECT task_code,parent_code,level,title_zh,title_en,semantic_roles_json,"
                "foundation_group,source_doc,source_page FROM domain_ontology_task WHERE task_code=:c"
            ), {"c": str(ref_id)}).mappings().first()
        if row:
            d = dict(row)
            code = d["task_code"]
            try:
                roles = json.loads(d.get("semantic_roles_json") or "[]")
            except (ValueError, TypeError):
                roles = []
            detail.update({
                "label": d["title_zh"] or d["title_en"], "labelEn": d["title_en"],
                "taskCode": code, "parentCode": d.get("parent_code"), "level": d["level"],
                "semanticRoles": roles, "foundationGroup": d.get("foundation_group"),
                "sourceDoc": d.get("source_doc"), "sourcePage": d.get("source_page"),
            })
            nids: list[str] = []
            if d.get("parent_code"):
                nids.append(f"task:{d['parent_code']}")
            for r in db.execute(text(
                "SELECT task_code FROM domain_ontology_task WHERE parent_code=:c ORDER BY task_code"
            ), {"c": code}).all():
                nids.append(f"task:{r[0]}")
            for r in db.execute(text(
                "SELECT n.id FROM ontology_node n JOIN ontology_edge e ON e.target_id=n.id "
                "WHERE e.source_id=:id AND e.relation_code='TASK_FOUNDATION'"
            ), {"id": ref_id}).all():
                nids.append(f"o:{r[0]}")
            for r in db.execute(text(
                "SELECT instance_id FROM instance_task WHERE task_code=:c"
            ), {"c": code}).all():
                nids.append(f"i:{r[0]}")
            neighbor_ids = list(dict.fromkeys(nids))
    elif kind == "instance":
        row = db.execute(
            text("SELECT * FROM instance WHERE id=:id AND classification <= :mc"),
            {"id": ref_id, "mc": max_clearance},
        ).mappings().first()
        if row:
            d = dict(row)
            detail.update({
                "label": d["label"], "layer": d.get("layer"),
                "sourceChannel": d["source_channel"], "confidence": d.get("confidence"),
                "lifecycleState": d.get("lifecycle_state"),
            })
            nids = [r[0] for r in db.execute(
                text("SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": ref_id}
            ).all()]
            neighbor_ids = [f"o:{n}" for n in nids]
        evidence = [dict(r) for r in db.execute(
            text("SELECT e.quote, e.page_no, e.char_start, e.char_end, p.text AS para_text "
                 "FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "
                 "LEFT JOIN paragraph p ON p.id=e.paragraph_id WHERE ie.instance_id=:i "
                 "ORDER BY e.page_no LIMIT 20"), {"i": ref_id}
        ).mappings().all()]
        detail["evidence"] = evidence
    elif kind == "term":
        row = db.execute(text("SELECT * FROM term WHERE id=:id"), {"id": ref_id}).mappings().first()
        if row:
            d = dict(row)
            detail.update({"label": d["canonical"], "definition": d.get("definition"), "domain": d.get("domain")})
            neighbor_ids = [f"o:{r[0]}" for r in db.execute(
                text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t"), {"t": ref_id}
            ).all()]
    else:
        row = db.execute(text("SELECT * FROM ontology_node WHERE id=:id"), {"id": ref_id}).mappings().first()
        if row:
            d = dict(row)
            detail.update({
                "label": d.get("label_zh"), "labelEn": d.get("label_en"),
                "layer": d["layer"], "dataGroup": d.get("data_group"),
                "definition": d.get("definition"),
            })
            # 本体节点的一跳邻居：本体边 + 实例挂接（含主归属）+ 术语实现
            nids: list[str] = []
            for r in db.execute(
                text("SELECT source_id,target_id FROM ontology_edge WHERE source_id=:id OR target_id=:id"),
                {"id": ref_id},
            ).all():
                other = r[1] if r[0] == ref_id else r[0]
                nids.append(f"o:{other}")
            for r in db.execute(
                text("SELECT instance_id FROM instance_node_link WHERE ontology_node_id=:id"), {"id": ref_id}
            ).all():
                nids.append(f"i:{r[0]}")
            for r in db.execute(
                text("SELECT id FROM instance WHERE ontology_node_id=:id AND classification <= :mc"),
                {"id": ref_id, "mc": max_clearance},
            ).all():
                nids.append(f"i:{r[0]}")
            for r in db.execute(
                text("SELECT term_id FROM term_ontology_link WHERE ontology_node_id=:id"), {"id": ref_id}
            ).all():
                nids.append(f"t:{r[0]}")
            neighbor_ids = list(dict.fromkeys(nids))
    detail["neighborIds"] = neighbor_ids
    detail["nodeKey"] = node_key
    return detail

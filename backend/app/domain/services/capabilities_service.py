"""能力扩展领域服务：文档属性 / 术语↔本体 / 抽取结果进术语 / 术语抽取进实例 / 语义网。"""
from __future__ import annotations

import json
import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.domain.services import audit_service
from app.domain.services.term_match import build_pattern, normalize_key
from app.infrastructure.repositories import capabilities_repo as repo
from app.infrastructure.repositories import document_repo, extraction_repo


# ---------- 文档管理属性 ----------

def get_attributes(db: Session, document_id: int, max_clearance: int) -> dict:
    row = db.execute(
        text("SELECT classification FROM document WHERE id=:id AND deleted_at IS NULL"),
        {"id": document_id},
    ).first()
    if not row or row[0] > max_clearance:
        raise NotFoundError("文档不存在")
    attrs = repo.get_attributes(db, document_id)
    if not attrs:
        raise NotFoundError("文档不存在")
    return attrs


def patch_attributes(db: Session, document_id: int, data: dict,
                     user_id: int, user_name: str, max_clearance: int) -> dict:
    before = get_attributes(db, document_id, max_clearance)
    if data.get("classification") is not None and data["classification"] > max_clearance:
        raise BadRequestError("密级不得高于当前用户权限")
    updated = repo.patch_attributes(db, document_id, data)
    audit_service.record(
        db, user_id, user_name, "patch_attributes", "document",
        resource_id=str(document_id), before={"classification": before.get("classification"),
                                              "title": before.get("title")},
        after={"classification": updated.get("classification"), "title": updated.get("title")},
        clearance=updated.get("classification", 0),
    )
    db.commit()
    return updated  # type: ignore[return-value]


# ---------- 术语 ----------

def list_terms(db: Session, search: str | None, language: str | None,
               limit: int, offset: int, max_clearance: int,
               workflow_status: str | None = None) -> dict:
    items, total = repo.list_terms(db, search, language, limit, offset,
                                   max_clearance, workflow_status)
    return {"items": items, "total": total, "page": offset // max(1, limit) + 1, "limit": limit}


def create_term(db: Session, *, canonical: str, language: str, definition: str | None,
                domain: str | None, classification: int, alts: list[str],
                user_id: int, user_name: str) -> dict:
    if not canonical or not canonical.strip():
        raise BadRequestError("术语不能为空")
    tid = repo.create_term(
        db, canonical=canonical.strip(), language=language, definition=definition,
        domain=domain, classification=classification, alts=alts, user_id=user_id,
    )
    audit_service.record(db, user_id, user_name, "term_create", "term",
                         resource_id=str(tid), after={"canonical": canonical})
    db.commit()
    return {"id": tid, "canonical": canonical, "language": language}


def update_term(db: Session, term_id: int, *, canonical: str | None, label_en: str | None,
                definition: str | None, domain: str | None,
                user_id: int, user_name: str, max_clearance: int) -> dict:
    """人工编辑术语候选；确认后或已进本体的术语不可改写。"""
    term = db.execute(
        text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL AND classification <= :mc"),
        {"t": term_id, "mc": max_clearance},
    ).mappings().first()
    if not term:
        raise NotFoundError("术语不存在")
    linked = db.execute(text(
        "SELECT COUNT(*) FROM term_ontology_link WHERE term_id=:t"), {"t": term_id}).scalar_one()
    if (term.get("workflow_status") or "confirmed") != "candidate" or linked:
        raise ConflictError("该术语已确认或已进入领域本体，不可修订；请新建候选")
    if canonical is not None and canonical.strip() and not any(
        "\u4e00" <= ch <= "\u9fff" for ch in canonical
    ):
        raise BadRequestError("领域本体主名称必须使用中文，英文名请填写在英文名称字段")
    before = {"canonical": term["canonical"], "labelEn": term.get("label_en"),
              "definition": term.get("definition"), "domain": term.get("domain")}
    updated = repo.update_term(db, term_id, canonical=canonical, label_en=label_en,
                               definition=definition, domain=domain)
    audit_service.record(db, user_id, user_name, "term_edit", "term",
                         resource_id=str(term_id), before=before,
                         after={k: updated.get(k) for k in before})
    db.commit()
    return updated


def confirm_term(db: Session, term_id: int, user_id: int, user_name: str,
                 max_clearance: int) -> dict:
    """最终确认候选术语：发布为稳定的冻结领域本体节点。"""
    term = db.execute(
        text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL AND classification <= :mc"),
        {"t": term_id, "mc": max_clearance},
    ).mappings().first()
    if not term:
        raise NotFoundError("术语不存在")
    if not any("\u4e00" <= ch <= "\u9fff" for ch in term["canonical"]):
        raise BadRequestError("请先填写中文主名称再确认")
    linked = db.execute(text(
        "SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t LIMIT 1"),
        {"t": term_id}).first()
    if linked:
        raise ConflictError("该术语已发布到领域本体，不可重复确认")
    node_id = repo.confirm_term(db, term_id, user_id)
    audit_service.record(db, user_id, user_name, "term_confirm", "term",
                         resource_id=str(term_id),
                         after={"canonical": term["canonical"], "ontologyNodeId": node_id,
                                "frozen": True})
    db.commit()
    return {"termId": term_id, "canonical": term["canonical"],
            "ontologyNodeId": node_id, "frozen": True}


def to_ontology(db: Session, term_id: int, user_id: int, user_name: str,
                max_clearance: int) -> dict:
    term = db.execute(
        text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL AND classification <= :mc"),
        {"t": term_id, "mc": max_clearance},
    ).mappings().first()
    if not term:
        raise NotFoundError("术语不存在")
    if (term.get("workflow_status") or "confirmed") == "candidate":
        raise ConflictError("候选术语需先人工编辑并最终确认，才能形成领域本体")
    node_id = repo.ensure_ontology_node_for_term(db, term_id, user_id)
    audit_service.record(db, user_id, user_name, "term_to_ontology", "term",
                         resource_id=str(term_id), after={"ontologyNodeId": node_id})
    db.commit()
    return {"termId": term_id, "canonical": term["canonical"], "ontologyNodeId": node_id}


def batch_to_ontology(db: Session, term_ids: list[int], all_terms: bool,
                      user_id: int, user_name: str, max_clearance: int) -> dict:
    if all_terms:
        term_ids = [r[0] for r in db.execute(
            text("SELECT id FROM term WHERE deleted_at IS NULL AND classification <= :mc"),
            {"mc": max_clearance},
        ).all()]
    done, skipped = 0, 0
    for tid in term_ids:
        try:
            to_ontology(db, tid, user_id, user_name, max_clearance)
            done += 1
        except (NotFoundError, ConflictError):
            skipped += 1
    return {"converted": done, "skipped": skipped, "termCount": len(term_ids)}


def ontology_nodes(db: Session, layer: str | None, search: str | None,
                   limit: int, offset: int) -> dict:
    items, total = repo.list_ontology_nodes(db, layer, search, limit, offset)
    return {"items": items, "total": total, "page": offset // max(1, limit) + 1, "limit": limit}


# ---------- 抽取结果 → 术语 ----------

def adopt_results_to_terms(db: Session, job_id: int, result_ids: list[int] | None,
                           all_results: bool, user_id: int, user_name: str,
                           max_clearance: int) -> dict:
    job = extraction_repo.get_job(db, job_id)
    if not job:
        raise NotFoundError("任务不存在")
    if all_results or result_ids is None:
        rows = db.execute(
            text("SELECT id FROM extraction_result WHERE job_id=:j"), {"j": job_id}
        ).all()
        result_ids = [r[0] for r in rows]
    if not result_ids:
        raise BadRequestError("无可采纳的抽取结果")
    result = repo.adopt_results_to_terms(db, result_ids, user_id)
    audit_service.record(db, user_id, user_name, "extraction_to_terms", "extraction_job",
                         resource_id=str(job_id), after=result)
    db.commit()
    return result


# ---------- 术语定向抽取 → 保存进知识实例 ----------

def _load_terms_for_extraction(db: Session, terms: list[str], max_clearance: int) -> list[dict]:
    """待抽取术语：显式给定 or 术语库全量（canonical + 英文别名 + 别名）。

    M14 后术语主名称统一为中文，而原文多为英文条令。抽取必须同时以中文主名与
    ``label_en`` 作为 surface，否则中文 surface 去英文文档匹配会 0 命中。
    """
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(surface: str, canonical: str, term_id: int | None,
            meta: dict | None = None) -> None:
        surface = (surface or "").strip()
        if len(surface) < 2:
            return
        key = (surface.lower(), canonical)
        if key in seen:
            return
        seen.add(key)
        out.append({"surface": surface, "canonical": canonical, "term_id": term_id,
                    **(meta or {})})

    def std_meta(standard_code: str | None, tid: int | None) -> dict:
        if not standard_code:
            return {}
        row = db.execute(
            text("SELECT element_type,dm2_group,dm2_relation_code,semantic_role,canonical_en "
                 "FROM standard_term WHERE term_code=:c"), {"c": standard_code}
        ).mappings().first()
        link = db.execute(
            text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t LIMIT 1"),
            {"t": tid},
        ).first() if tid else None
        return {
            "elementType": (row or {}).get("element_type") or "entity",
            "labelEn": (row or {}).get("canonical_en"),
            "dm2Group": (row or {}).get("dm2_group"),
            "dm2RelationCode": (row or {}).get("dm2_relation_code"),
            "semanticRole": (row or {}).get("semantic_role") or "SR-01",
            "standardTermCode": standard_code,
            "nodeId": str(link[0]) if link else None,
        }

    if terms:
        # 显式给定：既可能是中文主名，也可能是英文别名；查库补全另一语种 surface
        for t in terms:
            t = (t or "").strip()
            if not t:
                continue
            row = db.execute(
                text("SELECT id, canonical, label_en, standard_term_code FROM term "
                     "WHERE deleted_at IS NULL "
                     "AND classification <= :mc AND (canonical = :t OR label_en = :t "
                     "OR id IN (SELECT term_id FROM term_alt_label WHERE label=:t)) "
                     "ORDER BY CASE WHEN canonical=:t THEN 0 WHEN label_en=:t THEN 1 ELSE 2 END, id LIMIT 1"),
                {"mc": max_clearance, "t": t},
            ).mappings().first()
            if row:
                canonical = row["canonical"]
                tid = row["id"]
                meta = std_meta(row["standard_term_code"], tid)
                add(t, canonical, tid, meta)
                if row["label_en"]:
                    add(row["label_en"], canonical, tid, meta)
                for (alt,) in db.execute(
                    text("SELECT label FROM term_alt_label WHERE term_id=:t"), {"t": tid}
                ).all():
                    add(alt, canonical, tid, meta)
            else:
                add(t, t, None)
        return out

    rows = db.execute(
        text("SELECT id, canonical, label_en, standard_term_code FROM term "
             "WHERE deleted_at IS NULL AND classification <= :mc"),
        {"mc": max_clearance},
    ).mappings().all()
    for row in rows:
        meta = std_meta(row["standard_term_code"], row["id"])
        add(row["canonical"], row["canonical"], row["id"], meta)
        if row["label_en"]:
            add(row["label_en"], row["canonical"], row["id"], meta)
    alts = db.execute(
        text("SELECT a.label, a.term_id, t.canonical, t.standard_term_code "
             "FROM term_alt_label a JOIN term t ON t.id=a.term_id "
             "WHERE t.deleted_at IS NULL AND t.classification <= :mc"),
        {"mc": max_clearance},
    ).all()
    for label, tid, canonical, scode in alts:
        add(label, canonical, tid, std_meta(scode, tid))
    return out


def run_term_extraction(db: Session, *, document_id: int, version_id: int,
                        terms: list[str], user_id: int, user_name: str,
                        max_clearance: int) -> dict:
    doc = db.execute(
        text("SELECT * FROM document WHERE id=:id AND deleted_at IS NULL AND classification <= :mc"),
        {"id": document_id, "mc": max_clearance},
    ).mappings().first()
    if not doc:
        raise NotFoundError("文档不存在")
    ver = document_repo.get_version(db, version_id)
    if not ver or ver["document_id"] != document_id:
        raise BadRequestError("版本不属于该文档")

    term_defs = _load_terms_for_extraction(db, terms, max_clearance)
    if not term_defs:
        raise BadRequestError("无可抽取术语，请先维护术语库或显式传入")

    paragraphs, _ = document_repo.list_paragraphs(db, version_id, None, 10000, 0)
    if not paragraphs:
        raise BadRequestError("无可抽取段落，请先解析分段")

    job_id = repo.create_term_job(
        db, document_id=document_id, version_id=version_id,
        term_count=len(term_defs), params={"terms": terms}, user_id=user_id,
    )
    # 复用 extraction_job 作为候选容器（保持 evidence 外键链一致）
    ejob = extraction_repo.create_job(
        db, document_id=document_id, version_id=version_id,
        key=f"term-extract:{job_id}", source_range={"term_job_id": job_id},
        params={"source": "term_targeted"},
    )
    repo.set_term_job_extraction_id(db, job_id, ejob["id"], {"terms": terms})
    extraction_repo.update_job(db, ejob["id"], status="running")

    candidate_count = 0
    # 去重：同一 (段落, 术语) 只记一次
    seen: set[tuple[int, str]] = set()
    for p in paragraphs:
        text_content = p["text"]
        for td in term_defs:
            surface = td["surface"]
            pattern = build_pattern(surface)
            if not pattern:
                continue
            for m in pattern.finditer(text_content):
                # 用原文实际命中串归一化去重：同一术语的复数/连字符变体只记一次
                key = (p["id"], td["canonical"], normalize_key(m.group(0)))
                if key in seen:
                    continue
                seen.add(key)
                start, end = m.start(), m.end()
                quote = text_content[max(0, start - 20): min(len(text_content), end + 20)]
                payload = {
                    "label": td["canonical"],
                    "term": surface,
                    "term_id": td["term_id"],
                    "layer": "term",
                    "element_type": td.get("elementType") or "entity",
                    "elementType": td.get("elementType") or "entity",
                    "dm2Group": td.get("dm2Group"),
                    "dm2RelationCode": td.get("dm2RelationCode"),
                    "standardTermCode": td.get("standardTermCode"),
                    "labelEn": td.get("labelEn"),
                    "semantic_role": td.get("semanticRole") or "SR-01",
                    "semantic_roles": [td.get("semanticRole") or "SR-01"],
                    "ontology_node_id": td.get("nodeId"),
                    "evidence": {
                        "quote": quote, "char_start": start, "char_end": end,
                        "page_no": p["page_no"],
                    },
                }
                rid = extraction_repo.insert_result(
                    db, job_id=ejob["id"], para_id=p["id"], source_channel="llm",
                    provider="term-targeted", confidence=0.9, payload=payload,
                    conforms=True, violations=[],
                )
                extraction_repo.insert_evidence(
                    db, result_id=rid, para_id=p["id"], quote=quote,
                    char_start=start, char_end=end, page_no=p["page_no"], source_hash="",
                )
                candidate_count += 1
    extraction_repo.update_job(db, ejob["id"], status="done", channel_used="rule",
                               progress_json=json.dumps(
                                   {"total": len(paragraphs), "done": len(paragraphs),
                                    "candidates": candidate_count}, ensure_ascii=False))
    repo.finish_term_job(db, job_id, candidate_count=candidate_count, instance_count=0)
    result = {
        "jobId": job_id, "extractionJobId": ejob["id"], "documentId": document_id,
        "versionId": version_id, "termCount": len(term_defs),
        "candidateCount": candidate_count, "status": "done",
    }
    audit_service.record(db, user_id, user_name, "term_extraction", "document",
                         resource_id=str(document_id), after=result,
                         clearance=doc["classification"])
    db.commit()
    return result


def save_term_results_to_instances(db: Session, job_id: int,
                                   result_ids: list[int] | None, all_results: bool,
                                   classification: int | None, user_id: int, user_name: str,
                                   max_clearance: int) -> dict:
    tjob = repo.get_term_job(db, job_id)
    if not tjob:
        raise NotFoundError("术语抽取任务不存在")
    ejob_id = repo.get_term_job_extraction_id(db, job_id)
    if not ejob_id:
        raise NotFoundError("关联抽取任务不存在")
    if all_results or result_ids is None:
        rows = db.execute(
            text("SELECT id FROM extraction_result WHERE job_id=:j AND conforms=1"), {"j": ejob_id}
        ).all()
        result_ids = [r[0] for r in rows]
    doc_cls = int(classification if classification is not None else 0)
    if doc_cls > max_clearance:
        raise BadRequestError("密级超出权限")
    promoted, skipped = 0, 0
    from app.domain.services.review_service import promote_result
    for rid in result_ids:
        r = db.execute(
            text("SELECT * FROM extraction_result WHERE id=:id AND job_id=:j"),
            {"id": rid, "j": ejob_id},
        ).mappings().first()
        if not r:
            skipped += 1
            continue
        ev = db.execute(text("SELECT COUNT(*) FROM evidence WHERE result_id=:r"), {"r": rid}).scalar_one()
        if not ev:
            skipped += 1
            continue
        iid = promote_result(db, dict(r), classification=doc_cls, version_id=tjob["versionId"])
        _assign_term_views_domains(db, iid, dict(r))
        promoted += 1
    db.execute(
        text("UPDATE term_extraction_job SET instance_count=:n WHERE id=:j"),
        {"n": promoted, "j": job_id},
    )
    result = {"promoted": promoted, "skipped": skipped, "instanceCount": promoted}
    audit_service.record(db, user_id, user_name, "term_results_to_instances", "term_extraction_job",
                         resource_id=str(job_id), after=result, clearance=doc_cls)
    db.commit()
    return result


def _assign_term_views_domains(db: Session, instance_id: int, result: dict) -> None:
    """为术语实例补齐归属：领域/节点按术语的真实语义映射，视图挂 AV-2 集成字典。

    修复：术语抽取 payload 只含 term_id，不含 domain；原实现读 payload['domain']
    永远取不到，导致领域与本体节点挂接缺失。现从 term_id 反查 term.domain 与
    term_ontology_link（realizes 映射到 L0 本体节点），均为真实语义关联。
    """
    payload = json.loads(result.get("payload_json") or "{}")
    term_id = payload.get("term_id")
    domain = payload.get("dm2Group") or payload.get("domain")
    element_type = payload.get("elementType") or payload.get("element_type")
    roles = payload.get("semantic_roles") or ([payload["semantic_role"]] if payload.get("semantic_role") else [])
    if term_id:
        row = db.execute(
            text("SELECT domain,element_type,standard_term_code FROM term WHERE id=:t"),
            {"t": term_id},
        ).mappings().first()
        if row:
            domain = domain or row["domain"]
            element_type = element_type or row["element_type"]
        # 术语 realizes 的本体节点 -> 实例节点挂接
        links = db.execute(
            text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t"),
            {"t": term_id},
        ).all()
        for (nid,) in links:
            db.execute(
                text("INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),
                {"i": instance_id, "n": nid},
            )
    if payload.get("ontology_node_id"):
        db.execute(
            text("INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),
            {"i": instance_id, "n": str(payload["ontology_node_id"])},
        )
    if domain:
        db.execute(
            text("INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"),
            {"i": instance_id, "d": domain},
        )
    if element_type:
        db.execute(
            text("UPDATE instance SET element_type=:e WHERE id=:i"),
            {"e": element_type, "i": instance_id},
        )
    # 术语实例挂 AV-2 集成字典，并按六类要素语义角色投影到对应 DoDAF 视图
    views = {"AV-2"}
    if roles:
        from app.domain.services import domain_ontology_service
        views.update(domain_ontology_service.role_views(roles))
    if element_type == "rule":
        views.update({"OV-6a", "OV-6b"})
    elif element_type == "axiom":
        views.update({"AV-1", "AV-2"})
    elif element_type == "function":
        views.update({"OV-6b", "OV-6c"})
    elif element_type == "relation":
        views.update({"OV-3", "OV-4"})
    for v in views:
        db.execute(
            text("INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),
            {"i": instance_id, "v": v},
        )

"""要素抽取领域服务（灌数段5-6）：三级降级 → 契约闸门 → 入库。

- 前置：画像 confirmed（未确认禁止抽取，42200）。
- 逐段调用 DegradedProvider.complete，产出 CandidatePayload → 逐条过 C1~C9。
- conforms 判定：存在 error 违规→不入库正式知识，候选仍以 pending 落 extraction_result 供复核。
- evidence 必入库（有 evidence 的候选），无证据候选 C8 拒绝但保留审计轨迹。
- 幂等键 + progress_json 支持断点续跑；通道轨迹（channel_used/degraded_from）写审计。
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError
from app.domain.services import audit_service, domain_ontology_service, standard_terminology_service
from app.domain.services.validator import ValidationContext, validate_candidate
from app.infrastructure.ai.provider import DegradedProvider
from app.infrastructure.ai.prompts import CANDIDATE_SCHEMA, render_extraction_system
from app.infrastructure.ai import rule_extractor
from app.infrastructure.repositories import document_repo, extraction_repo, review_repo

# 单例降级编排器（熔断状态跨请求保持）
_provider: DegradedProvider | None = None


def _get_provider() -> DegradedProvider:
    global _provider
    if _provider is None:
        _provider = DegradedProvider(rule_extract_fn=rule_extractor.extract)
    return _provider


def _build_context(db: Session) -> ValidationContext:
    """从 DB 装配闸门上下文（本体节点、关系契约、已有边、术语库）。"""
    nodes, node_ids, node_kinds = [], set(), {}
    for r in db.execute(text("SELECT id,code,iri,label_zh,layer,data_group FROM ontology_node")):
        nid = r[1] or r[2]
        node_ids.add(str(r[0]))  # 数据库主键 ID（标准术语 L1 节点绑定用）
        node_ids.add(str(nid))
        node_ids.add(str(r[2]))
        node_kinds[str(r[0])] = r[5] or ""
        node_kinds[str(nid)] = r[5] or ""
        nodes.append({"id": r[0], "code": r[1], "iri": r[2], "label_zh": r[3],
                      "layer": r[4], "data_group": r[5]})
    rdom, rrange = {}, {}
    for r in db.execute(text("SELECT code,domain_group,range_group FROM relation_contract")):
        rdom[r[0]] = r[1] or ""
        rrange[r[0]] = r[2] or ""
    edges = {(r[0], r[1]) for r in db.execute(text("SELECT source_id,target_id FROM ontology_edge"))}
    terms = {r[0].strip().lower() for r in db.execute(text("SELECT canonical FROM term"))}
    for r in db.execute(text("SELECT canonical_zh, canonical_en FROM standard_term")):
        terms.add((r[0] or "").strip().lower())
        terms.add((r[1] or "").strip().lower())
    return ValidationContext(node_ids=node_ids, node_kinds=node_kinds,
                             relation_domains=rdom, relation_ranges=rrange,
                             edges=edges, known_terms=terms)


def create_job(db: Session, *, document_id: int, version_id: int, idempotency_key: str,
               user_id: int, user_name: str, ontology_scope: dict | None = None) -> dict:
    """段5-6：创建并执行抽取任务（幂等）。"""
    # 画像确认门禁
    profile = document_repo.get_profile(db, version_id)
    if not profile or profile.get("profile_status") != "confirmed":
        raise BadRequestError("画像未确认，禁止抽取")
    doc_classification = int(profile.get("classification") or 0)
    ver = document_repo.get_version(db, version_id)
    if not ver or ver["document_id"] != document_id:
        raise BadRequestError("版本不属于该文档")

    existing = extraction_repo.get_job_by_key(db, idempotency_key)
    if existing:
        return existing

    paragraphs, _ = document_repo.list_paragraphs(db, version_id, None, 10000, 0)
    if not paragraphs:
        raise BadRequestError("无可抽取段落，请先解析分段")

    ctx = _build_context(db)
    # 通用要素抽取严格依据领域本体（L1 概念/六类要素/DM2 关系契约）构建锚点索引
    scope = {k: v for k, v in (ontology_scope or {}).items()
             if k in ("elementTypes", "dataGroups", "domains") and v}
    std_index = standard_terminology_service.extraction_index(db, scope=scope or None)
    # 所选领域本体的 L1 节点进入校验上下文（不进提示词，避免淹没 LLM 上下文）
    std_node_codes = [str(v) for v in std_index["l1ByCode"].values()]
    # 词典索引注入规则通道常驻缓存，避免每段重复序列化上万条 surface
    rule_extractor.configure(std_index)
    # 提示词节点：冻结 L0 基础本体 + 本段命中的 ART 领域任务节点，避免 899 节点淹没上下文。
    foundation_nodes = [
        dict(r) for r in db.execute(text(
            "SELECT code,label_zh,data_group,layer FROM ontology_node WHERE layer='L0' ORDER BY id"
        )).mappings().all()
    ]

    job = extraction_repo.create_job(
        db, document_id=document_id, version_id=version_id, key=idempotency_key,
        source_range={"para_count": len(paragraphs), "version_id": version_id},
        params={"llm_mode": _get_provider().channel_used or "rule",
                "basis": "domain_ontology", "ontologyScope": scope,
                "anchorCount": std_index.get("anchorCount", 0)},
    )
    extraction_repo.update_job(db, job["id"], status="running",
                               started_at=datetime.now(timezone.utc).isoformat())

    provider = _get_provider()
    done = failed = conform_count = 0
    channels: set[str] = set()
    for p in paragraphs:
        para_text = p["text"]
        task_codes = domain_ontology_service.task_codes_in_text(para_text)
        task_nodes = domain_ontology_service.task_nodes_for_codes(db, task_codes)
        prompt_nodes = foundation_nodes + [
            {"code": f"ART-{t['task_code']}", "label_zh": t["title_zh"],
             "data_group": "Task", "layer": "L1"} for t in task_nodes
        ]
        node_codes = [n["code"] for n in prompt_nodes if n.get("code")] + std_node_codes
        messages = [
            {"role": "system", "content": render_extraction_system(
                prompt_nodes, p["id"], p["page_no"], para_text, task_nodes)},
            {"role": "user", "content": "请抽取知识候选。"
             + "__KG_CONTEXT__" + json.dumps({
                 "text": para_text, "para_id": p["id"], "page_no": p["page_no"],
                 "node_codes": node_codes, "task_nodes": task_nodes,
                 "ontologyScope": scope,
             }, ensure_ascii=False)},
        ]
        try:
            env = provider.complete(messages, CANDIDATE_SCHEMA, temperature=0)
            channels.add(env.meta.get("channel_used", "rule"))
            items = (env.data or {}).get("items", [])
            pctx = ValidationContext(**{**ctx.__dict__, "paragraph_text": para_text})
            for item in items:
                r = validate_candidate(item, pctx)
                conforms = r.conforms
                # 领域本体核对：ART 任务码 + 七要素期望覆盖
                task_code = item.get("taskCode") or domain_ontology_service.task_code_from_label(
                    str(item.get("label") or ""))
                domain_check = domain_ontology_service.check_candidate(
                    db, task_code=task_code, semantic_roles=list(item.get("semantic_roles") or []))
                item["domainCheck"] = domain_check
                if domain_check.get("status") == "partial":
                    r.violations.append({
                        "rule": "DOMAIN", "severity": "warning", "target_id": task_code,
                        "message_zh": "领域本体七要素未覆盖：" + "、".join(domain_check["missingRoles"]),
                    })
                # 机器候选统一记 source_channel='llm'，provider 记真实通道
                result_id = extraction_repo.insert_result(
                    db, job_id=job["id"], para_id=p["id"], source_channel="llm",
                    provider=env.meta.get("provider"), confidence=item.get("confidence"),
                    payload=item, conforms=conforms,
                    violations=[v.__dict__ for v in r.violations],
                )
                domain_ontology_service.save_check(db, result_id=result_id, check=domain_check)
                ev = item.get("evidence") or {}
                has_evidence = bool(ev.get("quote"))
                if has_evidence:
                    extraction_repo.insert_evidence(
                        db, result_id=result_id, para_id=p["id"], quote=ev["quote"],
                        char_start=ev.get("char_start", 0), char_end=ev.get("char_end", 0),
                        page_no=ev.get("page_no", p["page_no"]), source_hash="",
                    )
                # 段6->段7 衔接：conforming 且有证据的候选自动入复核队列
                if conforms and has_evidence:
                    review_repo.upsert_queue(
                        db, target_type="extraction_result", target_id=result_id,
                        classification=doc_classification, priority=1,
                    )
                conform_count += int(conforms)
            done += 1
        except Exception as exc:  # noqa: BLE001 - 单段失败记 error 可续跑
            failed += 1
            logging.getLogger(__name__).warning("段落 %s 抽取失败: %s", p["id"], exc)

    progress = {"total": len(paragraphs), "done": done, "failed": failed, "conforms": conform_count}
    channel_used = sorted(channels)[0] if channels else "rule"
    extraction_repo.update_job(
        db, job["id"], status="done", channel_used=channel_used,
        degraded_from_json=json.dumps(provider.degraded_from, ensure_ascii=False),
        progress_json=json.dumps(progress, ensure_ascii=False),
        finished_at=datetime.now(timezone.utc).isoformat(),
    )
    audit_service.record(
        db, user_id, user_name, "extraction_run", "extraction_job",
        resource_id=str(job["id"]),
        after={"channel": channel_used, "degraded_from": provider.degraded_from,
               "basis": "domain_ontology", "ontologyScope": scope,
               "anchorCount": std_index.get("anchorCount", 0), **progress},
    )
    db.commit()
    return extraction_repo.get_job(db, job["id"])  # type: ignore[return-value]


def llm_status() -> dict:
    """供 /health 反映当前通道与熔断状态。"""
    p = _get_provider()
    return {"channel": p.channel_used, "breakers": p.breaker_states()}


def save_extraction_results_to_instances(
    db: Session, *, job_id: int, result_ids: list[int] | None = None,
    all_results: bool = False, user_id: int, user_name: str, max_clearance: int,
) -> dict:
    """通用要素抽取（基于领域本体）的合规候选 → 正式知识实例。

    仅提升 conforms=1 且带真实证据锚点的候选；复用复核提升链路，保证
    本体节点链接、四维归属（版本/任务/视图/领域）、来源与生命周期完整。
    """
    from app.core.errors import ForbiddenError, NotFoundError
    from app.domain.services import lifecycle_service, review_service
    from app.infrastructure.repositories import instance_repo

    job = extraction_repo.get_job(db, job_id)
    if not job:
        raise NotFoundError("抽取任务不存在")
    if job["status"] != "done":
        raise BadRequestError("抽取任务尚未完成")
    doc = db.execute(text(
        "SELECT id,classification FROM document WHERE id=:id AND deleted_at IS NULL"
    ), {"id": job["document_id"]}).mappings().first()
    if not doc:
        raise NotFoundError("文档不存在")
    doc_cls = int(doc["classification"] or 0)
    if doc_cls > max_clearance:
        raise ForbiddenError("密级超出权限")

    if all_results or result_ids is None:
        rows = db.execute(text(
            "SELECT * FROM extraction_result WHERE job_id=:j AND conforms=1 ORDER BY id"),
            {"j": job_id},
        ).mappings().all()
    else:
        ids = [int(x) for x in result_ids]
        if not ids:
            return {"promoted": 0, "skipped": 0, "alreadyPromoted": 0, "instanceCount": 0}
        marks = ",".join(f":r{i}" for i in range(len(ids)))
        rows = db.execute(text(
            f"SELECT * FROM extraction_result WHERE job_id=:j AND conforms=1 AND id IN ({marks}) ORDER BY id"),
            {"j": job_id, **{f"r{i}": v for i, v in enumerate(ids)}},
        ).mappings().all()

    existing = {int(r[0]) for r in db.execute(
        text("SELECT result_id FROM instance WHERE result_id IS NOT NULL AND deleted_at IS NULL")
    ).all()}
    promoted = skipped = already = 0
    for row in rows:
        rid = int(row["id"])
        if rid in existing:
            already += 1
            continue
        ev = db.execute(text("SELECT COUNT(*) FROM evidence WHERE result_id=:r"), {"r": rid}).scalar_one()
        if not ev:
            skipped += 1
            continue
        iid = review_service.promote_result(
            db, dict(row), classification=doc_cls, version_id=job["version_id"])
        db.execute(text("UPDATE extraction_result SET review_status='approved' WHERE id=:id"), {"id": rid})
        lifecycle_service.on_review_approved(db, "instance", iid, reviewer_id=user_id)
        instance_repo.set_lifecycle_state(db, iid, "approved")
        existing.add(rid)
        promoted += 1
    result = {"promoted": promoted, "skipped": skipped,
              "alreadyPromoted": already, "instanceCount": promoted}
    audit_service.record(
        db, user_id, user_name, "extraction_results_to_instances", "extraction_job",
        resource_id=str(job_id), after=result, clearance=doc_cls,
    )
    db.commit()
    return result

"""复核服务（段7）：复核队列、决策、approved 提升正式实例、冲突检测。

门禁（继承设计文档）：
- 仅 approved 才提升 instance；rejected 保持原候选不动。
- 所有决策写审计（append-only）。
- 复核中发现新冲突 -> 建 conflict_report，候选保持 pending。
- 密级不足 -> ForbiddenError（不暴露资源是否存在）。
"""
from __future__ import annotations

import json
import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.domain.services import audit_service, domain_ontology_service, lifecycle_service
from app.infrastructure.repositories import instance_repo, lifecycle_repo, review_repo

VALID_TARGETS = {"extraction_result", "instance", "term_alignment", "conflict"}


def _resolve_node(db: Session, node_ref: str | None) -> int:
    """把候选的 ontology_node_id（可能是 code/iri/label）解析成本体节点 id。"""
    if node_ref:
        row = db.execute(
            text("SELECT id FROM ontology_node WHERE iri=:r OR code=:r OR label_zh=:r OR label_en=:r LIMIT 1"),
            {"r": str(node_ref)},
        ).first()
        if row:
            return int(row[0])
    # 兜底：取 L0/Activity 或首个 L0 节点，保证实例必有本体归属（可人工校正）
    row = db.execute(
        text("SELECT id FROM ontology_node WHERE layer='L0' ORDER BY id LIMIT 1")
    ).first()
    if not row:
        raise ConflictError("本体节点为空，无法提升实例")
    return int(row[0])


def _get_result(db: Session, result_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM extraction_result WHERE id=:id"), {"id": result_id}
    ).mappings().first()
    return dict(row) if row else None


def _get_evidence_ids(db: Session, result_id: int) -> list[int]:
    return [r[0] for r in db.execute(
        text("SELECT id FROM evidence WHERE result_id=:id ORDER BY id"), {"id": result_id}
    ).all()]


def _classify_layer(layer: str | None) -> str | None:
    """候选 layer(term/entity/relation) -> 实例 layer(L0/L1)；非契约值忽略。"""
    return "L1" if layer in ("entity", "relation", "term") else None


def _infer_version_id(db: Session, result: dict) -> int | None:
    """从抽取任务或证据段落反推真实文档版本，保证实例可按条令筛选。"""
    row = db.execute(
        text("SELECT version_id FROM extraction_job WHERE id=:j"),
        {"j": result.get("job_id")},
    ).first()
    if row and row[0]:
        return int(row[0])
    row = db.execute(
        text("SELECT p.version_id FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "
             "WHERE e.result_id=:r LIMIT 1"), {"r": result["id"]}
    ).first()
    return int(row[0]) if row and row[0] else None


def _infer_task_code(db: Session, result: dict) -> str | None:
    """按证据段落前序 ART 标题推断领域任务码（真实有据，最长前缀匹配）。"""
    row = db.execute(
        text("SELECT p.id,p.version_id FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "
             "WHERE e.result_id=:r ORDER BY p.id LIMIT 1"), {"r": result["id"]}
    ).first()
    if not row:
        return None
    pid, vid = int(row[0]), int(row[1])
    rows = db.execute(text(
        "SELECT p.id,p.text FROM paragraph p WHERE p.version_id=:v AND p.id<=:pid "
        "AND p.text LIKE '%ART %' ORDER BY p.id DESC LIMIT 40"
    ), {"v": vid, "pid": pid}).all()
    known = [r[0] for r in db.execute(text("SELECT task_code FROM domain_ontology_task")).all()]
    for _, txt in rows:
        m = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", txt or "")
        if not m:
            continue
        code = m.group(1)
        matches = [k for k in known if code == k or code.startswith(k + ".")]
        if matches:
            return max(matches, key=len)
    return None


def promote_result(db: Session, result: dict, *, classification: int,
                   version_id: int | None) -> int:
    """把一条 approved extraction_result 提升为正式实例（含四维归属 + 生命周期跟踪）。"""
    payload = json.loads(result.get("payload_json") or "{}")
    node_ref = payload.get("ontology_node_id")
    node_id = _resolve_node(db, node_ref)
    evidence_ids = _get_evidence_ids(db, result["id"])
    # 本体维：主节点 + 关系端点节点（若有）
    node_links = [node_id]
    rel = payload.get("relation") or {}
    for key in ("domain_node_id", "range_node_id"):
        ref = rel.get(key)
        if ref:
            nid = _resolve_node(db, ref)
            if nid not in node_links:
                node_links.append(nid)

    # 领域本体维：任务码 → 任务节点 + 基础本体映射 + 七要素推荐视图
    task_code = payload.get("taskCode") or domain_ontology_service.task_code_from_label(
        str(payload.get("label") or "")) or _infer_task_code(db, result)
    tasks: list[str] = []
    views: list[str] = []
    domains: list[str] = []
    if task_code:
        task_row = db.execute(text(
            "SELECT n.id,t.semantic_roles_json FROM domain_ontology_task t "
            "LEFT JOIN ontology_node n ON n.code='ART-'||t.task_code "
            "WHERE t.task_code=:c"), {"c": task_code}).first()
        if task_row:
            tasks.append(task_code)
            if task_row[0] is not None and int(task_row[0]) not in node_links:
                node_links.append(int(task_row[0]))
            roles = json.loads(task_row[1] or "[]")
            views = domain_ontology_service.role_views(roles)
            domains = [r[0] for r in db.execute(text(
                "SELECT DISTINCT foundation_group FROM domain_task_element "
                "WHERE task_code=:c AND foundation_group IS NOT NULL"), {"c": task_code}).all()]
            for nid in [r[0] for r in db.execute(text(
                    "SELECT foundation_node_id FROM domain_task_element "
                    "WHERE task_code=:c AND foundation_node_id IS NOT NULL"), {"c": task_code}).all()]:
                if int(nid) not in node_links:
                    node_links.append(int(nid))

    # 标准术语集锚定：六类要素 + DM2 归属 + 视图投影
    element_type = payload.get("elementType") or payload.get("element_type")
    roles_std = payload.get("semantic_roles") or []
    dm2_group = payload.get("dm2Group")
    if dm2_group and dm2_group not in domains:
        domains.append(dm2_group)
    if roles_std:
        for v in domain_ontology_service.role_views(roles_std):
            if v not in views:
                views.append(v)
    if element_type == "rule":
        for v in ("OV-6a", "OV-6b"):
            if v not in views:
                views.append(v)
    elif element_type == "axiom":
        for v in ("AV-1", "AV-2"):
            if v not in views:
                views.append(v)
    elif element_type == "function":
        for v in ("OV-6b", "OV-6c"):
            if v not in views:
                views.append(v)
    elif element_type == "relation":
        for v in ("OV-3", "OV-4"):
            if v not in views:
                views.append(v)
    if "AV-2" not in views and (payload.get("standardTermCode") or element_type):
        views.append("AV-2")
    if element_type:
        l0_row = db.execute(
            text("SELECT id FROM ontology_node WHERE layer='L0' AND data_group=:g LIMIT 1"),
            {"g": dm2_group},
        ).first() if dm2_group else None
        if l0_row and int(l0_row[0]) not in node_links:
            node_links.append(int(l0_row[0]))

    iid = instance_repo.promote(
        db,
        ontology_node_id=node_id,
        label=payload.get("label") or f"候选#{result['id']}",
        label_en=payload.get("labelEn"),
        layer=_classify_layer(payload.get("layer")),
        source_channel=result.get("source_channel") or "llm",
        confidence=result.get("confidence"),
        version_id=version_id,
        result_id=result["id"],
        classification=classification,
        evidence_ids=evidence_ids,
        node_links=node_links,
        views=views, domains=domains, tasks=tasks,
        element_type=element_type,
    )
    # 生命周期自动跟踪：candidate（review_status=pending 候选）
    lifecycle_service.track_candidate(
        db, "instance", iid, meta={"autoTracked": True, "fromResult": result["id"]}
    )
    return iid


def decide(db: Session, *, target_type: str, target_id: int, decision: str,
           note: str | None, user_id: int, user_name: str,
           max_clearance: int, changes: dict | None = None) -> dict:
    """复核决策：approved/rejected；approved 提升实例；全程审计。"""
    if target_type not in VALID_TARGETS:
        raise BadRequestError(f"不支持的复核目标: {target_type}")
    if decision not in ("approved", "rejected"):
        raise BadRequestError("decision 必须是 approved 或 rejected")

    queue = review_repo.get_queue_by_target(db, target_type, target_id)
    if not queue:
        raise NotFoundError("复核项不存在")
    if queue["classification"] > max_clearance:
        raise ForbiddenError("无权限")
    if queue["status"] == "done":
        raise ConflictError("该复核项已处理")

    before = {"target_type": target_type, "target_id": target_id,
              "status": queue["status"]}
    after: dict = {"decision": decision, "note": note}

    if target_type == "extraction_result" and decision == "approved":
        result = _get_result(db, target_id)
        if not result:
            raise NotFoundError("候选不存在")
        if not result.get("conforms"):
            raise ConflictError("契约校验未通过的候选不可采纳")
        ev_ids = _get_evidence_ids(db, target_id)
        if not ev_ids:
            raise ConflictError("无证据锚点的候选不可提升为实例")
        # 复核中发现冲突（多源不一致）：建 conflict_report，保持 pending
        conflict = detect_conflict(db, result, ev_ids)
        if conflict:
            lifecycle_repo.insert_conflict(
                db, conflict_type=conflict["type"], subject=conflict["subject"],
                source_a=conflict["source_a"], source_b=conflict["source_b"],
                difference=conflict["difference"], suggestion=conflict["suggestion"],
                classification=queue["classification"],
            )
            audit_service.record(db, user_id, user_name, "review_conflict", target_type,
                                 resource_id=str(target_id), before=before,
                                 after={"reason": "conflict_detected"},
                                 clearance=queue["classification"])
            return {"decision": "pending", "reason": "conflict_detected",
                    "message": "发现冲突，候选保持待复核"}

        iid = promote_result(db, result, classification=queue["classification"],
                             version_id=_infer_version_id(db, result))
        db.execute(
            text("UPDATE extraction_result SET review_status='approved' WHERE id=:id"),
            {"id": target_id},
        )
        after["instance_id"] = iid
        # 复核 approved -> 实例生命周期 approved + published_at
        lifecycle_service.on_review_approved(db, "instance", iid,
                                              reviewer_id=user_id)
        instance_repo.set_lifecycle_state(db, iid, "approved")

    elif decision == "rejected":
        if target_type == "extraction_result":
            db.execute(
                text("UPDATE extraction_result SET review_status='rejected' WHERE id=:id"),
                {"id": target_id},
            )
        elif target_type == "instance":
            inst = instance_repo.get_instance(db, target_id)
            if not inst:
                raise NotFoundError("实例不存在")
            if inst["classification"] > max_clearance:
                raise ForbiddenError("无权限")
            instance_repo.set_lifecycle_state(db, target_id, "retracted")
            lifecycle_service.on_review_rejected(db, "instance", target_id)

    review_repo.insert_decision(
        db, queue_id=queue["id"], target_type=target_type, target_id=target_id,
        decision=decision, reviewer_id=user_id, note=note,
        before=before, after=after,
    )
    review_repo.mark_queue(db, queue["id"], "done", claim_by=user_id)
    audit_service.record(db, user_id, user_name, "review_decision", target_type,
                         resource_id=str(target_id), before=before, after=after,
                         clearance=queue["classification"])
    return after


def detect_conflict(db: Session, result: dict, evidence_ids: list[int]) -> dict | None:
    """冲突检测【设计】：同一段落出现语义相近但标签不同的 approved 候选 -> 冲突。"""
    payload = json.loads(result.get("payload_json") or "{}")
    label = (payload.get("label") or "").strip()
    para_id = result.get("para_id")
    if not label or not para_id:
        return None
    # 找同段落、已 approved、标签相同但本体节点不同的候选
    rows = db.execute(
        text(
            "SELECT r.id, r.payload_json FROM extraction_result r "
            "WHERE r.para_id=:p AND r.review_status='approved' AND r.id<>:me"
        ),
        {"p": para_id, "me": result["id"]},
    ).all()
    for other_id, other_json in rows:
        other = json.loads(other_json or "{}")
        if (other.get("label") or "").strip() == label:
            if other.get("ontology_node_id") != payload.get("ontology_node_id"):
                return {
                    "type": "label_node_mismatch",
                    "subject": label,
                    "source_a": f"result#{result['id']}",
                    "source_b": f"result#{other_id}",
                    "difference": "同段落同标签归属不同本体节点",
                    "suggestion": "人工裁决归属，优先保留已 approved 版本",
                }
    return None

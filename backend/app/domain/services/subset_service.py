"""裁剪服务（M6 §4 六步算法）：硬过滤→标签命中→视图投影→证据强度→闭包补全→一致性报告。

产出 manifest（12 项），scope=local_view，禁止被视为完整本体；
导出按接收方 maxClearance 二次裁剪并写审计。
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError
from app.domain.services import audit_service, consistency
from app.infrastructure.repositories import subset_repo

CAP = 500  # 单次裁剪实例上限，超出标记 truncated


def _load_filters(filters: dict) -> dict:
    return {
        "viewCodes": filters.get("viewCodes") or [],
        "nodeIds": filters.get("nodeIds") or [],
        "taskCodes": filters.get("taskCodes") or [],
        "domains": filters.get("domains") or [],
        "domainTags": filters.get("domainTags") or [],
        "businessTypes": filters.get("businessTypes") or [],
        "levelTags": filters.get("levelTags") or [],
        "knowledgeStatus": filters.get("knowledgeStatus"),
        "evidenceStrength": filters.get("evidenceStrength"),
        "timeRange": filters.get("timeRange"),
        "spaceTokens": filters.get("spaceTokens") or [],
        "documentSources": filters.get("documentSources") or [],
        "includeOntologyClosure": filters.get("includeOntologyClosure", True),
        "maxClearance": int(filters.get("maxClearance", 3)),
    }


def _candidate_instances(db: Session, f: dict) -> tuple[list[dict], list[str]]:
    """步骤 1~3：硬过滤(密级/状态/文档有效期) + 标签命中 + 视图投影。"""
    mc = f["maxClearance"]
    where = ["i.classification <= :mc", "i.deleted_at IS NULL"]
    params: dict[str, Any] = {"mc": mc}
    joins: list[str] = []

    # 状态硬过滤
    if f["knowledgeStatus"]:
        where.append("i.lifecycle_state = :ks")
        params["ks"] = f["knowledgeStatus"]

    # 文档有效期（timeRange 命中 effective_from/to）
    tr = f["timeRange"] or {}
    if tr.get("from") or tr.get("to"):
        joins.append("LEFT JOIN doctrine_profile dp ON dp.version_id=i.version_id")
        if tr.get("from"):
            where.append("(dp.effective_from IS NULL OR dp.effective_from >= :tf)")
            params["tf"] = tr["from"]
        if tr.get("to"):
            where.append("(dp.effective_to IS NULL OR dp.effective_to <= :tt)")
            params["tt"] = tr["to"]

    # 文档来源（按 version_id 过滤）
    if f["documentSources"]:
        ph = ",".join(f":ds{i}" for i in range(len(f["documentSources"])))
        where.append(f"i.version_id IN ({ph})")
        for i, v in enumerate(f["documentSources"]):
            params[f"ds{i}"] = v

    # 标签命中：领域/业务/层级 tag 命中画像（OR 任一命中）
    tags = f["domainTags"] + f["businessTypes"] + f["levelTags"]
    if tags:
        joins.append("LEFT JOIN doctrine_profile dp2 ON dp2.version_id=i.version_id")
        conditions = []
        for i, tag in enumerate(tags):
            key = f"tag{i}"
            params[key] = f"%{tag}%"
            conditions.append(
                f"(dp2.domain_tags_json LIKE :{key} OR dp2.business_types_json LIKE :{key} "
                f"OR dp2.level_tags_json LIKE :{key})"
            )
        where.append("(" + " OR ".join(conditions) + ")")

    # 视图投影
    if f["viewCodes"]:
        joins.append("JOIN instance_view iv ON iv.instance_id=i.id")
        ph = ",".join(f":vc{i}" for i in range(len(f["viewCodes"])))
        where.append(f"iv.view_code IN ({ph})")
        for i, v in enumerate(f["viewCodes"]):
            params[f"vc{i}"] = v

    # 节点过滤
    if f["nodeIds"]:
        joins.append("LEFT JOIN instance_node_link il ON il.instance_id=i.id")
        ph = ",".join(f":nd{i}" for i in range(len(f["nodeIds"])))
        where.append(f"(i.ontology_node_id IN ({ph}) OR il.ontology_node_id IN ({ph}))")
        for i, v in enumerate(f["nodeIds"]):
            params[f"nd{i}"] = v

    # 任务/领域归属（ domains 用 domain_group，taskCodes 用 task_code）
    if f["domains"]:
        joins.append("LEFT JOIN instance_domain idm ON idm.instance_id=i.id")
        ph = ",".join(f":dm{i}" for i in range(len(f["domains"])))
        where.append(f"idm.domain_group IN ({ph})")
        for i, v in enumerate(f["domains"]):
            params[f"dm{i}"] = v
    if f["taskCodes"]:
        joins.append("LEFT JOIN instance_task it ON it.instance_id=i.id")
        ph = ",".join(f":tc{i}" for i in range(len(f["taskCodes"])))
        where.append(f"it.task_code IN ({ph})")
        for i, v in enumerate(f["taskCodes"]):
            params[f"tc{i}"] = v

    jsql = " ".join(dict.fromkeys(joins))
    wsql = " AND ".join(where)
    rows = db.execute(
        text(
            f"SELECT DISTINCT i.* FROM instance i {jsql} WHERE {wsql} "
            f"ORDER BY i.id LIMIT :cap"
        ),
        {**params, "cap": CAP},
    ).mappings().all()
    return [dict(r) for r in rows], wsql


def _evidence_for(db: Session, instance_ids: list[int]) -> list[dict]:
    if not instance_ids:
        return []
    ph = ",".join(f":e{i}" for i in range(len(instance_ids)))
    rows = db.execute(
        text(
            f"SELECT e.id, e.instance_id, e.page_no, e.quote, e.char_start, e.char_end, "
            f"dv.version_no, d.doc_no FROM evidence e "
            f"LEFT JOIN instance_evidence ie ON ie.evidence_id=e.id "
            f"LEFT JOIN paragraph p ON p.id=e.paragraph_id "
            f"LEFT JOIN document_version dv ON dv.id=p.version_id "
            f"LEFT JOIN document d ON d.id=p.document_id "
            f"WHERE ie.instance_id IN ({ph}) ORDER BY e.page_no, e.char_start LIMIT :cap"
        ),
        {**{f"e{i}": v for i, v in enumerate(instance_ids)}, "cap": CAP * 2},
    ).mappings().all()
    return [dict(r) for r in rows]


def _build_manifest(db: Session, f: dict, instances: list[dict],
                    warnings: list[str]) -> dict[str, Any]:
    instance_ids = [x["id"] for x in instances]
    node_ids = list({x["ontology_node_id"] for x in instances if x["ontology_node_id"]})

    # 步骤 4：证据强度（evidence + lifecycle review_state）
    evidence = _evidence_for(db, instance_ids)
    ev_by_inst: dict[int, int] = {}
    for e in evidence:
        ev_by_inst[e["instance_id"]] = ev_by_inst.get(e["instance_id"], 0) + 1
    for iid in instance_ids:
        if ev_by_inst.get(iid, 0) == 0:
            warnings.append(f"实例 {iid} 无证据锚点")

    # 步骤 5：闭包补全
    closure: list[dict] = []
    edges: list[dict] = []
    if f["includeOntologyClosure"] and node_ids:
        ph = ",".join(f":n{i}" for i in range(len(node_ids)))
        params = {f"n{i}": v for i, v in enumerate(node_ids)}
        closure = [dict(r) for r in db.execute(
            text(
                f"SELECT DISTINCT c.ancestor_id, c.descendant_id, c.depth, n.code, n.label_zh AS label "
                f"FROM ontology_closure c JOIN ontology_node n ON n.id=c.ancestor_id "
                f"WHERE c.descendant_id IN ({ph}) OR c.ancestor_id IN ({ph}) "
                f"ORDER BY c.depth"
            ),
            {**params, **{f"n{i}": v for i, v in enumerate(node_ids)}},
        ).mappings().all()]
        params2 = params
        edges = [dict(r) for r in db.execute(
            text(
                f"SELECT DISTINCT source_id, target_id, relation_code, impl_status FROM ontology_edge "
                f"WHERE source_id IN ({ph}) OR target_id IN ({ph})"
            ),
            params2,
        ).mappings().all()]
        closure = closure[:500]

    # 步骤 3 附：视图定义
    views: list[dict] = []
    if f["viewCodes"]:
        ph = ",".join(f":v{i}" for i in range(len(f["viewCodes"])))
        views = [dict(r) for r in db.execute(
            text(f"SELECT code, name_zh, coverage, kind FROM dodaf_view WHERE code IN ({ph})"),
            {f"v{i}": v for i, v in enumerate(f["viewCodes"])},
        ).mappings().all()]

    # 术语表：与实例有关联的术语（就近取 seed 全量，local_view 标注）
    terms = [dict(r) for r in db.execute(
        text("SELECT canonical, definition, domain, classification FROM term "
             "WHERE deleted_at IS NULL AND classification <= :mc ORDER BY id LIMIT :cap"),
        {"mc": f["maxClearance"], "cap": CAP},
    ).mappings().all()]

    # 版本清单
    versions: list[dict] = []
    vids = list({x["version_id"] for x in instances if x["version_id"]})
    if vids:
        ph = ",".join(f":vi{i}" for i in range(len(vids)))
        versions = [dict(r) for r in db.execute(
            text(f"SELECT id, version_no, version_type, page_count FROM document_version WHERE id IN ({ph})"),
            {f"vi{i}": v for i, v in enumerate(vids)},
        ).mappings().all()]

    # 步骤 6：一致性报告
    report = consistency.check_batch(db, instance_ids, f["maxClearance"])
    for issue in report.issues:
        warnings.append(f"[{issue['kind']}] {issue['message']}")

    truncated = len(instances) >= CAP
    return {
        "ontology": {"scope": "local_view", "nodes": closure, "edges": edges,
                     "note": "局部视图子集，非完整本体"},
        "instances": [{
            "id": x["id"], "label": x["label"], "layer": x["layer"],
            "ontologyNodeId": x["ontology_node_id"], "classification": x["classification"],
            "lifecycleState": x["lifecycle_state"], "confidence": x["confidence"],
            "evidenceCount": ev_by_inst.get(x["id"], 0),
        } for x in instances],
        "views": views,
        "terms": terms,
        "evidenceIndex": [{
            "id": e["id"], "instanceId": e["instance_id"], "pageNo": e["page_no"],
            "quote": e["quote"], "charStart": e["char_start"], "charEnd": e["char_end"],
            "versionNo": e["version_no"], "docNo": e["doc_no"],
        } for e in evidence],
        "versions": versions,
        "conditions": {k: v for k, v in f.items() if k != "includeOntologyClosure"},
        "classification": {"scope": "local_view", "maxClearance": f["maxClearance"],
                           "exportRule": "按接收方 maxClearance 二次裁剪"},
        "consistencyReport": {"passed": report.passed, "issues": report.issues},
        "changelog": [{"action": "subset_generated", "scope": "local_view",
                       "instanceCount": len(instance_ids), "truncated": truncated}],
        "queryTemplates": [{"name": "instance_search", "params": ["q", "viewCode", "nodeId"]},
                           {"name": "impact_analyze", "params": ["targetType", "targetId", "depth"]}],
        "visualConfig": {"mode": "local_view", "badge": "局部视图，非完整本体"},
        "_warnings": warnings,
        "_truncated": truncated,
    }


def preview(db: Session, filters: dict) -> dict:
    f = _load_filters(filters)
    instances, _ = _candidate_instances(db, f)
    warnings: list[str] = []
    manifest = _build_manifest(db, f, instances, warnings)
    return {
        "instanceCount": len(instances),
        "viewCount": len(manifest["views"]),
        "termCount": len(manifest["terms"]),
        "evidenceCount": len(manifest["evidenceIndex"]),
        "warnings": warnings,
    }


def create(db: Session, *, name: str, owner_id: int, user_name: str,
           filters: dict, publish: bool) -> dict:
    f = _load_filters(filters)
    instances, _ = _candidate_instances(db, f)
    warnings: list[str] = []
    manifest = _build_manifest(db, f, instances, warnings)
    row = subset_repo.create(db, name=name, owner_id=owner_id, filters=f,
                             manifest=manifest, classification=f["maxClearance"],
                             publish=publish)
    audit_service.record(db, owner_id, user_name, "subset_create", "knowledge_subset",
                         resource_id=str(row["id"]),
                         after={"status": row["status"], "instanceCount": len(instances)})
    return subset_repo.to_dto(row)


def export(db: Session, sid: int, *, recipient_clearance: int,
           user_id: int, user_name: str, creator_clearance: int) -> dict:
    row = subset_repo.get(db, sid)
    if not row:
        raise NotFoundError("裁剪包不存在")
    if recipient_clearance > creator_clearance:
        raise ForbiddenError("接收方密级不得高于导出者密级")
    if row["classification"] > creator_clearance:
        raise ForbiddenError("无权限：裁剪包密级高于当前用户")

    manifest = subset_repo.manifest_of(row)
    # 二次裁剪：剔除高于接收方密级的实例/术语/证据
    manifest["instances"] = [x for x in manifest.get("instances", [])
                             if x.get("classification", 0) <= recipient_clearance]
    manifest["terms"] = [x for x in manifest.get("terms", [])
                         if x.get("classification", 0) <= recipient_clearance]
    allowed = {x["id"] for x in manifest["instances"]}
    manifest["evidenceIndex"] = [x for x in manifest.get("evidenceIndex", [])
                                 if x.get("instanceId") in allowed]
    manifest["exportMeta"] = {"subsetId": sid, "recipientClearance": recipient_clearance,
                              "scope": "local_view"}
    audit_service.record(db, user_id, user_name, "subset_export", "knowledge_subset",
                         resource_id=str(sid), clearance=recipient_clearance,
                         after={"item_count": len(manifest["instances"]),
                                "recipient_clearance": recipient_clearance})
    return manifest

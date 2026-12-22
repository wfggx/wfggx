"""裁剪服务（M6 §4 六步算法）：硬过滤→标签命中→视图投影→证据强度→闭包补全→一致性报告。

产出 manifest（12 项），scope=local_view，禁止被视为完整本体；
导出按接收方 maxClearance 二次裁剪并写审计。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import ForbiddenError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service, consistency  # 引入 app.domain.services：审计服务
from app.infrastructure.repositories import subset_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

CAP = 500  # 单次裁剪实例上限，超出标记 truncated


def _load_filters(filters: dict) -> dict: # 调用 _load_filters：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "viewCodes": filters.get("viewCodes") or [], # 映射 viewCodes → filters.get("viewCodes") or []，用于筛选与中文展示
        "nodeIds": filters.get("nodeIds") or [], # 映射 nodeIds → filters.get("nodeIds") or []，用于筛选与中文展示
        "taskCodes": filters.get("taskCodes") or [], # 映射 taskCodes → filters.get("taskCodes") or []，用于筛选与中文展示
        "domains": filters.get("domains") or [],  # 处理领域来源集合
        "domainTags": filters.get("domainTags") or [], # 映射 domainTags → filters.get("domainTags") or []，用于筛选与中文展示
        "businessTypes": filters.get("businessTypes") or [], # 映射 businessTypes → filters.get("businessTypes") or []，用于筛选与中文展示
        "levelTags": filters.get("levelTags") or [], # 映射 levelTags → filters.get("levelTags") or []，用于筛选与中文展示
        "knowledgeStatus": filters.get("knowledgeStatus"), # 映射 knowledgeStatus → filters.get("knowledgeStatus")，用于筛选与中文展示
        "evidenceStrength": filters.get("evidenceStrength"), # 映射 evidenceStrength → filters.get("evidenceStrength")，用于筛选与中文展示
        "timeRange": filters.get("timeRange"), # 映射 timeRange → filters.get("timeRange")，用于筛选与中文展示
        "spaceTokens": filters.get("spaceTokens") or [], # 映射 spaceTokens → filters.get("spaceTokens") or []，用于筛选与中文展示
        "documentSources": filters.get("documentSources") or [], # 映射 documentSources → filters.get("documentSources") or []，用于筛选与中文展示
        "includeOntologyClosure": filters.get("includeOntologyClosure", True), # 映射 includeOntologyClosure → filters.get("includeOntologyClosure", True)，用于筛选与中文展示
        "maxClearance": int(filters.get("maxClearance", 3)), # 映射 maxClearance → int(filters.get("maxClearance", 3))，用于筛选与中文展示
    }


def _candidate_instances(db: Session, f: dict) -> tuple[list[dict], list[str]]: # 调用 _candidate_instances：执行对应业务步骤
    """步骤 1~3：硬过滤(密级/状态/文档有效期) + 标签命中 + 视图投影。"""
    mc = f["maxClearance"] # 设定 mc：保存当前步骤处理结果
    where = ["i.classification <= :mc", "i.deleted_at IS NULL"]  # 设定 where：密级、软删除时间
    params: dict[str, Any] = {"mc": mc}  # 设定 请求参数：请求参数
    joins: list[str] = [] # 接口入参 joins，由调用方按契约传入

    # 状态硬过滤
    if f["knowledgeStatus"]:
        where.append("i.lifecycle_state = :ks") # 调用 append：追加条目到集合
        params["ks"] = f["knowledgeStatus"]  # 设定 请求参数：请求参数

    # 文档有效期（timeRange 命中 effective_from/to）
    tr = f["timeRange"] or {}
    if tr.get("from") or tr.get("to"):  # 条件判定：tr.get("from") or tr.get("to"):，命中后进入对应处理分支
        joins.append("LEFT JOIN doctrine_profile dp ON dp.version_id=i.version_id")  # 接收版本归属入参，供本步骤按该维度处理
        if tr.get("from"):  # 条件判定：tr.get("from"):，命中后进入对应处理分支
            where.append("(dp.effective_from IS NULL OR dp.effective_from >= :tf)") # 调用 append：追加条目到集合
            params["tf"] = tr["from"]  # 设定 请求参数：请求参数
        if tr.get("to"):  # 条件判定：tr.get("to"):，命中后进入对应处理分支
            where.append("(dp.effective_to IS NULL OR dp.effective_to <= :tt)") # 调用 append：追加条目到集合
            params["tt"] = tr["to"]  # 设定 请求参数：请求参数

    # 文档来源（按 version_id 过滤）
    if f["documentSources"]:
        ph = ",".join(f":ds{i}" for i in range(len(f["documentSources"]))) # 调用 len：获取集合长度
        where.append(f"i.version_id IN ({ph})")  # 执行调用：版本归属
        for i, v in enumerate(f["documentSources"]):  # 遍历处理：i, v in enumerate(f["documentSources"]):，逐项执行下方逻辑
            params[f"ds{i}"] = v  # 设定 请求参数：请求参数

    # 标签命中：领域/业务/层级 tag 命中画像（OR 任一命中）
    tags = f["domainTags"] + f["businessTypes"] + f["levelTags"]
    if tags:  # 条件判定：tags:，命中后进入对应处理分支
        joins.append("LEFT JOIN doctrine_profile dp2 ON dp2.version_id=i.version_id")  # 接收版本归属入参，供本步骤按该维度处理
        conditions = [] # 设定 conditions：保存当前步骤处理结果
        for i, tag in enumerate(tags):  # 遍历处理：i, tag in enumerate(tags):，逐项执行下方逻辑
            key = f"tag{i}" # 设定 key：保存当前步骤处理结果
            params[key] = f"%{tag}%"  # 设定 请求参数：请求参数
            conditions.append( # 调用 append：追加条目到集合
                f"(dp2.domain_tags_json LIKE :{key} OR dp2.business_types_json LIKE :{key} " # 按业务契约完成当前步骤处理
                f"OR dp2.level_tags_json LIKE :{key})" # 按业务契约完成当前步骤处理
            )
        where.append("(" + " OR ".join(conditions) + ")") # 调用 join：执行对应业务步骤

    # 视图投影
    if f["viewCodes"]:
        joins.append("JOIN instance_view iv ON iv.instance_id=i.id") # 调用 append：追加条目到集合
        ph = ",".join(f":vc{i}" for i in range(len(f["viewCodes"]))) # 调用 len：获取集合长度
        where.append(f"iv.view_code IN ({ph})")  # 执行调用：DoDAF 视图码
        for i, v in enumerate(f["viewCodes"]):  # 遍历处理：i, v in enumerate(f["viewCodes"]):，逐项执行下方逻辑
            params[f"vc{i}"] = v  # 设定 请求参数：请求参数

    # 节点过滤
    if f["nodeIds"]:
        joins.append("LEFT JOIN instance_node_link il ON il.instance_id=i.id") # 调用 append：追加条目到集合
        ph = ",".join(f":nd{i}" for i in range(len(f["nodeIds"]))) # 调用 len：获取集合长度
        where.append(f"(i.ontology_node_id IN ({ph}) OR il.ontology_node_id IN ({ph}))")  # 执行调用：本体节点锚点
        for i, v in enumerate(f["nodeIds"]):  # 遍历处理：i, v in enumerate(f["nodeIds"]):，逐项执行下方逻辑
            params[f"nd{i}"] = v  # 设定 请求参数：请求参数

    # 任务/领域归属（ domains 用 domain_group，taskCodes 用 task_code）
    if f["domains"]:
        joins.append("LEFT JOIN instance_domain idm ON idm.instance_id=i.id") # 调用 append：追加条目到集合
        ph = ",".join(f":dm{i}" for i in range(len(f["domains"])))  # 设定 ph：领域来源集合
        where.append(f"idm.domain_group IN ({ph})") # 调用 IN：执行对应业务步骤
        for i, v in enumerate(f["domains"]):  # 遍历处理：领域来源集合，逐项执行下方逻辑
            params[f"dm{i}"] = v  # 设定 请求参数：请求参数
    if f["taskCodes"]:  # 条件判定：f["taskCodes"]:，命中后进入对应处理分支
        joins.append("LEFT JOIN instance_task it ON it.instance_id=i.id") # 调用 append：追加条目到集合
        ph = ",".join(f":tc{i}" for i in range(len(f["taskCodes"]))) # 调用 len：获取集合长度
        where.append(f"it.task_code IN ({ph})")  # 执行调用：ART 任务码
        for i, v in enumerate(f["taskCodes"]):  # 遍历处理：i, v in enumerate(f["taskCodes"]):，逐项执行下方逻辑
            params[f"tc{i}"] = v  # 设定 请求参数：请求参数

    jsql = " ".join(dict.fromkeys(joins)) # 调用 fromkeys：执行对应业务步骤
    wsql = " AND ".join(where) # 调用 join：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            f"SELECT DISTINCT i.* FROM instance i {jsql} WHERE {wsql} "  # 处理知识实例
            f"ORDER BY i.id LIMIT :cap" # 按业务契约完成当前步骤处理
        ),
        {**params, "cap": CAP},  # 处理请求参数
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], wsql # 调用 dict：执行对应业务步骤


def _evidence_for(db: Session, instance_ids: list[int]) -> list[dict]: # 调用 _evidence_for：执行对应业务步骤
    if not instance_ids:  # 条件判定：not instance_ids:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    ph = ",".join(f":e{i}" for i in range(len(instance_ids))) # 调用 len：获取集合长度
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            f"SELECT e.id, e.instance_id, e.page_no, e.quote, e.char_start, e.char_end, "  # 处理字符起始偏移、字符结束偏移
            f"dv.version_no, d.doc_no FROM evidence e "  # 处理证据锚点
            f"LEFT JOIN instance_evidence ie ON ie.evidence_id=e.id " # 传入或设定 对应字段：按业务契约赋值
            f"LEFT JOIN paragraph p ON p.id=e.paragraph_id " # 传入或设定 对应字段：按业务契约赋值
            f"LEFT JOIN document_version dv ON dv.id=p.version_id "  # 设定 文档版本表：版本归属
            f"LEFT JOIN document d ON d.id=p.document_id "  # 设定 浏览器文档对象：文档归属
            f"WHERE ie.instance_id IN ({ph}) ORDER BY e.page_no, e.char_start LIMIT :cap"  # 处理字符起始偏移
        ),
        {**{f"e{i}": v for i, v in enumerate(instance_ids)}, "cap": CAP * 2}, # 调用 enumerate：带序号遍历集合
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def _build_manifest(db: Session, f: dict, instances: list[dict], # 调用 _build_manifest：执行对应业务步骤
                    warnings: list[str]) -> dict[str, Any]: # 字段 warnings，定义数据结构契约
    instance_ids = [x["id"] for x in instances] # 设定 instance_ids：保存当前步骤处理结果
    node_ids = list({x["ontology_node_id"] for x in instances if x["ontology_node_id"]})  # 设定 node_ids：本体节点锚点

    # 步骤 4：证据强度（evidence + lifecycle review_state）
    evidence = _evidence_for(db, instance_ids)
    ev_by_inst: dict[int, int] = {} # 接口入参 ev_by_inst，由调用方按契约传入
    for e in evidence:  # 遍历处理：证据锚点，逐项执行下方逻辑
        ev_by_inst[e["instance_id"]] = ev_by_inst.get(e["instance_id"], 0) + 1 # 调用 get：按键读取字段值
    for iid in instance_ids:  # 遍历处理：iid in instance_ids:，逐项执行下方逻辑
        if ev_by_inst.get(iid, 0) == 0:  # 条件判定：ev_by_inst.get(iid, 0) == 0:，命中后进入对应处理分支
            warnings.append(f"实例 {iid} 无证据锚点") # 调用 append：追加条目到集合

    # 步骤 5：闭包补全
    closure: list[dict] = []
    edges: list[dict] = [] # 接口入参 edges，由调用方按契约传入
    if f["includeOntologyClosure"] and node_ids:  # 条件判定：f["includeOntologyClosure"] and node_ids:，命中后进入对应处理分支
        ph = ",".join(f":n{i}" for i in range(len(node_ids))) # 调用 len：获取集合长度
        params = {f"n{i}": v for i, v in enumerate(node_ids)}  # 设定 请求参数：请求参数
        closure = [dict(r) for r in db.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                f"SELECT DISTINCT c.ancestor_id, c.descendant_id, c.depth, n.code, n.label_zh AS label "  # 处理中文标签、中文字段标签映射、编码
                f"FROM ontology_closure c JOIN ontology_node n ON n.id=c.ancestor_id "  # 设定 本体节点表：本体节点表
                f"WHERE c.descendant_id IN ({ph}) OR c.ancestor_id IN ({ph}) " # 调用 IN：执行对应业务步骤
                f"ORDER BY c.depth" # 按业务契约完成当前步骤处理
            ),
            {**params, **{f"n{i}": v for i, v in enumerate(node_ids)}},  # 处理请求参数
        ).mappings().all()] # 调用 all：执行对应业务步骤
        params2 = params  # 设定 params2：请求参数
        edges = [dict(r) for r in db.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                f"SELECT DISTINCT source_id, target_id, relation_code, impl_status FROM ontology_edge "  # 处理本体边表、实现状态、关系起点、关系终点
                f"WHERE source_id IN ({ph}) OR target_id IN ({ph})"  # 处理关系起点、关系终点
            ),
            params2, # 按业务契约完成当前步骤处理
        ).mappings().all()] # 调用 all：执行对应业务步骤
        closure = closure[:500] # 设定 closure：保存当前步骤处理结果

    # 步骤 3 附：视图定义
    views: list[dict] = []
    if f["viewCodes"]:  # 条件判定：f["viewCodes"]:，命中后进入对应处理分支
        ph = ",".join(f":v{i}" for i in range(len(f["viewCodes"]))) # 调用 len：获取集合长度
        views = [dict(r) for r in db.execute( # 调用 execute：执行数据库语句
            text(f"SELECT code, name_zh, coverage, kind FROM dodaf_view WHERE code IN ({ph})"),  # 处理编码
            {f"v{i}": v for i, v in enumerate(f["viewCodes"])}, # 调用 enumerate：带序号遍历集合
        ).mappings().all()] # 调用 all：执行对应业务步骤

    # 术语表：与实例有关联的术语（就近取 seed 全量，local_view 标注）
    terms = [dict(r) for r in db.execute(
        text("SELECT canonical, definition, domain, classification FROM term "  # 处理密级、权威定义、领域来源、运行术语库
             "WHERE deleted_at IS NULL AND classification <= :mc ORDER BY id LIMIT :cap"),  # 设定 密级、软删除时间：密级、软删除时间
        {"mc": f["maxClearance"], "cap": CAP}, # 按业务契约完成当前步骤处理
    ).mappings().all()] # 调用 all：执行对应业务步骤

    # 版本清单
    versions: list[dict] = []
    vids = list({x["version_id"] for x in instances if x["version_id"]})  # 设定 vids：版本归属
    if vids:  # 条件判定：vids:，命中后进入对应处理分支
        ph = ",".join(f":vi{i}" for i in range(len(vids))) # 调用 len：获取集合长度
        versions = [dict(r) for r in db.execute( # 调用 execute：执行数据库语句
            text(f"SELECT id, version_no, version_type, page_count FROM document_version WHERE id IN ({ph})"),  # 处理文档版本表
            {f"vi{i}": v for i, v in enumerate(vids)}, # 调用 enumerate：带序号遍历集合
        ).mappings().all()] # 调用 all：执行对应业务步骤

    # 步骤 6：一致性报告
    report = consistency.check_batch(db, instance_ids, f["maxClearance"])
    for issue in report.issues:  # 遍历处理：issue in report.issues:，逐项执行下方逻辑
        warnings.append(f"[{issue['kind']}] {issue['message']}") # 调用 append：追加条目到集合

    truncated = len(instances) >= CAP # 调用 len：获取集合长度
    return { # 返回当前计算或渲染结果
        "ontology": {"scope": "local_view", "nodes": closure, "edges": edges, # 映射 ontology → {"scope": "local_view", "nodes": closure, "edges": edges，用于筛选与中文展示
                     "note": "局部视图子集，非完整本体"}, # 映射 note → 局部视图子集，非完整本体"}，用于筛选与中文展示
        "instances": [{ # 映射 instances → [{，用于筛选与中文展示
            "id": x["id"], "label": x["label"], "layer": x["layer"],  # 处理本体层级、中文字段标签映射
            "ontologyNodeId": x["ontology_node_id"], "classification": x["classification"],  # 处理本体节点锚点、密级
            "lifecycleState": x["lifecycle_state"], "confidence": x["confidence"],  # 处理置信度
            "evidenceCount": ev_by_inst.get(x["id"], 0), # 映射 evidenceCount → ev_by_inst.get(x["id"], 0)，用于筛选与中文展示
        } for x in instances], # 按业务契约完成当前步骤处理
        "views": views, # 映射 views → views，用于筛选与中文展示
        "terms": terms, # 映射 terms → terms，用于筛选与中文展示
        "evidenceIndex": [{ # 映射 evidenceIndex → [{，用于筛选与中文展示
            "id": e["id"], "instanceId": e["instance_id"], "pageNo": e["page_no"],  # 处理知识实例标识
            "quote": e["quote"], "charStart": e["char_start"], "charEnd": e["char_end"],  # 处理字符起始偏移、字符结束偏移
            "versionNo": e["version_no"], "docNo": e["doc_no"], # 映射 versionNo → e["version_no"], "docNo": e["doc_no"]，用于筛选与中文展示
        } for e in evidence],  # 处理证据锚点
        "versions": versions, # 映射 versions → versions，用于筛选与中文展示
        "conditions": {k: v for k, v in f.items() if k != "includeOntologyClosure"},  # 设定 数据条目：数据条目
        "classification": {"scope": "local_view", "maxClearance": f["maxClearance"],  # 处理密级
                           "exportRule": "按接收方 maxClearance 二次裁剪"}, # 映射 exportRule → 按接收方 maxClearance 二次裁剪"}，用于筛选与中文展示
        "consistencyReport": {"passed": report.passed, "issues": report.issues}, # 映射 consistencyReport → {"passed": report.passed, "issues": report.issues}，用于筛选与中文展示
        "changelog": [{"action": "subset_generated", "scope": "local_view",  # 处理动作要素
                       "instanceCount": len(instance_ids), "truncated": truncated}], # 映射 instanceCount → len(instance_ids), "truncated": truncated}]，用于筛选与中文展示
        "queryTemplates": [{"name": "instance_search", "params": ["q", "viewCode", "nodeId"]},  # 处理请求参数、名称
                           {"name": "impact_analyze", "params": ["targetType", "targetId", "depth"]}],  # 处理请求参数、名称
        "visualConfig": {"mode": "local_view", "badge": "局部视图，非完整本体"}, # 映射 visualConfig → {"mode": "local_view", "badge": "局部视图，非完整本体"}，用于筛选与中文展示
        "_warnings": warnings, # 映射 _warnings → warnings，用于筛选与中文展示
        "_truncated": truncated, # 映射 _truncated → truncated，用于筛选与中文展示
    }


def preview(db: Session, filters: dict) -> dict: # 调用 preview：执行对应业务步骤
    f = _load_filters(filters) # 调用 _load_filters：执行对应业务步骤
    instances, _ = _candidate_instances(db, f) # 调用 _candidate_instances：执行对应业务步骤
    warnings: list[str] = [] # 接口入参 warnings，由调用方按契约传入
    manifest = _build_manifest(db, f, instances, warnings) # 调用 _build_manifest：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "instanceCount": len(instances), # 映射 instanceCount → len(instances)，用于筛选与中文展示
        "viewCount": len(manifest["views"]), # 映射 viewCount → len(manifest["views"])，用于筛选与中文展示
        "termCount": len(manifest["terms"]), # 映射 termCount → len(manifest["terms"])，用于筛选与中文展示
        "evidenceCount": len(manifest["evidenceIndex"]), # 映射 evidenceCount → len(manifest["evidenceIndex"])，用于筛选与中文展示
        "warnings": warnings, # 映射 warnings → warnings，用于筛选与中文展示
    }


def create(db: Session, *, name: str, owner_id: int, user_name: str,  # 定义 create：操作人名称、名称
           filters: dict, publish: bool) -> dict: # 字段 filters，定义数据结构契约
    f = _load_filters(filters) # 调用 _load_filters：执行对应业务步骤
    instances, _ = _candidate_instances(db, f) # 调用 _candidate_instances：执行对应业务步骤
    warnings: list[str] = [] # 接口入参 warnings，由调用方按契约传入
    manifest = _build_manifest(db, f, instances, warnings) # 调用 _build_manifest：执行对应业务步骤
    row = subset_repo.create(db, name=name, owner_id=owner_id, filters=f,  # 设定 row：名称
                             manifest=manifest, classification=f["maxClearance"],  # 设定 manifest：密级
                             publish=publish) # 设定 publish：保存当前步骤处理结果
    audit_service.record(db, owner_id, user_name, "subset_create", "knowledge_subset",  # 记录审计：审计服务、操作人名称
                         resource_id=str(row["id"]), # 调用 str：转换为字符串
                         after={"status": row["status"], "instanceCount": len(instances)})  # 设定 after：状态
    return subset_repo.to_dto(row) # 调用 to_dto：执行对应业务步骤


def export(db: Session, sid: int, *, recipient_clearance: int,  # 定义 export：导出
           user_id: int, user_name: str, creator_clearance: int) -> dict:  # 处理操作人名称、操作人标识
    row = subset_repo.get(db, sid) # 调用 get：按键读取字段值
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        raise NotFoundError("裁剪包不存在")  # 抛出异常：NotFoundError("裁剪包不存在")，中止当前流程并向上层传播
    if recipient_clearance > creator_clearance:  # 条件判定：recipient_clearance > creator_clearance:，命中后进入对应处理分支
        raise ForbiddenError("接收方密级不得高于导出者密级")  # 抛出异常：ForbiddenError("接收方密级不得高于导出者密级")，中止当前流程并向上层传播
    if row["classification"] > creator_clearance:  # 条件判定：密级，命中后进入对应处理分支
        raise ForbiddenError("无权限：裁剪包密级高于当前用户")  # 抛出异常：ForbiddenError("无权限：裁剪包密级高于当前用户")，中止当前流程并向上层传播

    manifest = subset_repo.manifest_of(row) # 调用 manifest_of：执行对应业务步骤
    # 二次裁剪：剔除高于接收方密级的实例/术语/证据
    manifest["instances"] = [x for x in manifest.get("instances", [])
                             if x.get("classification", 0) <= recipient_clearance]  # 条件判定：密级，命中后进入对应处理分支
    manifest["terms"] = [x for x in manifest.get("terms", []) # 调用 get：按键读取字段值
                         if x.get("classification", 0) <= recipient_clearance]  # 条件判定：密级，命中后进入对应处理分支
    allowed = {x["id"] for x in manifest["instances"]} # 设定 allowed：保存当前步骤处理结果
    manifest["evidenceIndex"] = [x for x in manifest.get("evidenceIndex", []) # 调用 get：按键读取字段值
                                 if x.get("instanceId") in allowed]  # 条件判定：知识实例标识，命中后进入对应处理分支
    manifest["exportMeta"] = {"subsetId": sid, "recipientClearance": recipient_clearance, # 传入或设定 对应字段：按业务契约赋值
                              "scope": "local_view"} # 映射 scope → local_view，用于筛选与中文展示
    audit_service.record(db, user_id, user_name, "subset_export", "knowledge_subset",  # 记录审计：审计服务、操作人名称、操作人标识
                         resource_id=str(sid), clearance=recipient_clearance,  # 设定 resource_id：密级权限
                         after={"item_count": len(manifest["instances"]), # 调用 len：获取集合长度
                                "recipient_clearance": recipient_clearance}) # 映射 recipient_clearance → recipient_clearance})，用于筛选与中文展示
    return manifest # 返回当前计算或渲染结果

"""复核服务（段7）：复核队列、决策、approved 提升正式实例、冲突检测。

门禁（继承设计文档）：
- 仅 approved 才提升 instance；rejected 保持原候选不动。
- 所有决策写审计（append-only）。
- 复核中发现新冲突 -> 建 conflict_report，候选保持 pending。
- 密级不足 -> ForbiddenError（不暴露资源是否存在）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service, domain_ontology_service, lifecycle_service  # 引入 app.domain.services：领域本体服务、生命周期服务、审计服务
from app.infrastructure.repositories import instance_repo, lifecycle_repo, review_repo  # 引入 app.infrastructure.repositories：知识实例仓储

VALID_TARGETS = {"extraction_result", "instance", "term_alignment", "conflict"}  # 设定 VALID_TARGETS：抽取候选结果表、知识实例、冲突检测


def _resolve_node(db: Session, node_ref: str | None) -> int: # 调用 _resolve_node：执行对应业务步骤
    """把候选的 ontology_node_id（可能是 code/iri/label）解析成本体节点 id。"""
    if node_ref:  # 条件判定：node_ref:，命中后进入对应处理分支
        row = db.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM ontology_node WHERE iri=:r OR code=:r OR label_zh=:r OR label_en=:r LIMIT 1"),  # 设定 本体节点表：中文标签、英文标签、编码
            {"r": str(node_ref)}, # 调用 str：转换为字符串
        ).first() # 调用 first：执行对应业务步骤
        if row:  # 条件判定：row:，命中后进入对应处理分支
            return int(row[0]) # 调用 int：转换为整数
    # 兜底：取 L0/Activity 或首个 L0 节点，保证实例必有本体归属（可人工校正）
    row = db.execute(
        text("SELECT id FROM ontology_node WHERE layer='L0' ORDER BY id LIMIT 1")  # 设定 本体节点表、本体层级：本体节点表、本体层级
    ).first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        raise ConflictError("本体节点为空，无法提升实例")  # 抛出异常：ConflictError("本体节点为空，无法提升实例")，中止当前流程并向上层传播
    return int(row[0]) # 调用 int：转换为整数


def _get_result(db: Session, result_id: int) -> dict | None: # 调用 _get_result：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM extraction_result WHERE id=:id"), {"id": result_id}  # 设定 抽取候选结果表：抽取候选结果表
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def _get_evidence_ids(db: Session, result_id: int) -> list[int]: # 调用 _get_evidence_ids：执行对应业务步骤
    return [r[0] for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM evidence WHERE result_id=:id ORDER BY id"), {"id": result_id}  # 设定 证据锚点：证据锚点
    ).all()] # 调用 all：执行对应业务步骤


def _classify_layer(layer: str | None) -> str | None:  # 定义 _classify_layer：本体层级
    """候选 layer(term/entity/relation) -> 实例 layer(L0/L1)；非契约值忽略。"""
    return "L1" if layer in ("entity", "relation", "term") else None  # 返回关系、实体要素、本体层级，作为本步骤输出


def _infer_version_id(db: Session, result: dict) -> int | None:  # 定义 _infer_version_id：结果
    """从抽取任务或证据段落反推真实文档版本，保证实例可按条令筛选。"""
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT version_id FROM extraction_job WHERE id=:j"),  # 设定 抽取任务表、版本归属：抽取任务表、版本归属
        {"j": result.get("job_id")},  # 处理结果
    ).first() # 调用 first：执行对应业务步骤
    if row and row[0]:  # 条件判定：row and row[0]:，命中后进入对应处理分支
        return int(row[0]) # 调用 int：转换为整数
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT p.version_id FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "  # 设定 版本归属、证据锚点：版本归属、证据锚点
             "WHERE e.result_id=:r LIMIT 1"), {"r": result["id"]} # 传入或设定 对应字段：结果
    ).first() # 调用 first：执行对应业务步骤
    return int(row[0]) if row and row[0] else None # 调用 int：转换为整数


def _infer_task_code(db: Session, result: dict) -> str | None:  # 定义 _infer_task_code：结果
    """按证据段落前序 ART 标题推断领域任务码（真实有据，最长前缀匹配）。"""
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT p.id,p.version_id FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "  # 设定 版本归属、证据锚点：版本归属、证据锚点
             "WHERE e.result_id=:r ORDER BY p.id LIMIT 1"), {"r": result["id"]} # 传入或设定 对应字段：结果
    ).first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    pid, vid = int(row[0]), int(row[1]) # 调用 int：转换为整数
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT p.id,p.text FROM paragraph p WHERE p.version_id=:v AND p.id<=:pid "  # 设定 版本归属：版本归属
        "AND p.text LIKE '%ART %' ORDER BY p.id DESC LIMIT 40" # 按业务契约完成当前步骤处理
    ), {"v": vid, "pid": pid}).all() # 调用 all：执行对应业务步骤
    known = [r[0] for r in db.execute(text("SELECT task_code FROM domain_ontology_task")).all()]  # 设定 known：ART 任务码
    for _, txt in rows:  # 遍历处理：_, txt in rows:，逐项执行下方逻辑
        m = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", txt or "") # 调用 search：执行对应业务步骤
        if not m:  # 条件判定：not m:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        code = m.group(1)  # 设定 编码：编码
        matches = [k for k in known if code == k or code.startswith(k + ".")]  # 设定 matches：编码
        if matches:  # 条件判定：matches:，命中后进入对应处理分支
            return max(matches, key=len) # 调用 max：执行对应业务步骤
    return None # 返回当前计算或渲染结果


def promote_result(db: Session, result: dict, *, classification: int,  # 定义 promote_result：密级、结果
                   version_id: int | None) -> int:  # 处理版本归属
    """把一条 approved extraction_result 提升为正式实例（含四维归属 + 生命周期跟踪）。"""
    payload = json.loads(result.get("payload_json") or "{}")  # 设定 结构化载荷：结果
    node_ref = payload.get("ontology_node_id")  # 设定 node_ref：本体节点锚点、结构化载荷
    node_id = _resolve_node(db, node_ref) # 调用 _resolve_node：执行对应业务步骤
    evidence_ids = _get_evidence_ids(db, result["id"])  # 设定 evidence_ids：结果
    # 本体维：主节点 + 关系端点节点（若有）
    node_links = [node_id]
    rel = payload.get("relation") or {}  # 设定 rel：关系、结构化载荷
    for key in ("domain_node_id", "range_node_id"):  # 遍历处理：key in ("domain_node_id", "range_node_id"):，逐项执行下方逻辑
        ref = rel.get(key) # 调用 get：按键读取字段值
        if ref:  # 条件判定：ref:，命中后进入对应处理分支
            nid = _resolve_node(db, ref) # 调用 _resolve_node：执行对应业务步骤
            if nid not in node_links:  # 条件判定：nid not in node_links:，命中后进入对应处理分支
                node_links.append(nid) # 调用 append：追加条目到集合

    # 领域本体维：任务码 → 任务节点 + 基础本体映射 + 七要素推荐视图
    task_code = payload.get("taskCode") or domain_ontology_service.task_code_from_label(
        str(payload.get("label") or "")) or _infer_task_code(db, result)  # 执行调用：结构化载荷、结果、中文字段标签映射
    tasks: list[str] = [] # 接口入参 tasks，由调用方按契约传入
    views: list[str] = [] # 接口入参 views，由调用方按契约传入
    domains: list[str] = []  # 设定 领域来源集合：领域来源集合
    if task_code:  # 条件判定：ART 任务码，命中后进入对应处理分支
        task_row = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT n.id,t.semantic_roles_json FROM domain_ontology_task t " # 按业务契约完成当前步骤处理
            "LEFT JOIN ontology_node n ON n.code='ART-'||t.task_code "  # 设定 本体节点表、编码：ART 任务码
            "WHERE t.task_code=:c"), {"c": task_code}).first()  # 接收ART 任务码入参，供本步骤按该维度处理
        if task_row:  # 条件判定：task_row:，命中后进入对应处理分支
            tasks.append(task_code)  # 执行调用：ART 任务码
            if task_row[0] is not None and int(task_row[0]) not in node_links:  # 条件判定：task_row[0] is not None and int(task_row[0]) ，命中后进入对应处理分支
                node_links.append(int(task_row[0])) # 调用 int：转换为整数
            roles = json.loads(task_row[1] or "[]") # 调用 loads：解析 JSON 文本为对象
            views = domain_ontology_service.role_views(roles)  # 设定 views：领域本体服务
            domains = [r[0] for r in db.execute(text(  # 设定 领域来源集合：领域来源集合
                "SELECT DISTINCT foundation_group FROM domain_task_element " # 按业务契约完成当前步骤处理
                "WHERE task_code=:c AND foundation_group IS NOT NULL"), {"c": task_code}).all()]  # 接收ART 任务码入参，供本步骤按该维度处理
            for nid in [r[0] for r in db.execute(text(  # 遍历处理：nid in [r[0] for r in db.execute(text(，逐项执行下方逻辑
                    "SELECT foundation_node_id FROM domain_task_element " # 按业务契约完成当前步骤处理
                    "WHERE task_code=:c AND foundation_node_id IS NOT NULL"), {"c": task_code}).all()]:  # 接收ART 任务码入参，供本步骤按该维度处理
                if int(nid) not in node_links:  # 条件判定：int(nid) not in node_links:，命中后进入对应处理分支
                    node_links.append(int(nid)) # 调用 int：转换为整数

    # 标准术语集锚定：六类要素 + DM2 归属 + 视图投影
    element_type = payload.get("elementType") or payload.get("element_type")
    roles_std = payload.get("semantic_roles") or []  # 设定 roles_std：结构化载荷
    dm2_group = payload.get("dm2Group")  # 设定 dm2_group：结构化载荷
    if dm2_group and dm2_group not in domains:  # 条件判定：领域来源集合，命中后进入对应处理分支
        domains.append(dm2_group)  # 执行调用：领域来源集合
    if roles_std:  # 条件判定：roles_std:，命中后进入对应处理分支
        for v in domain_ontology_service.role_views(roles_std):  # 遍历处理：领域本体服务，逐项执行下方逻辑
            if v not in views:  # 条件判定：v not in views:，命中后进入对应处理分支
                views.append(v) # 调用 append：追加条目到集合
    if element_type == "rule":  # 条件判定：本体要素类型、规则通道，命中后进入对应处理分支
        for v in ("OV-6a", "OV-6b"):  # 遍历处理：v in ("OV-6a", "OV-6b"):，逐项执行下方逻辑
            if v not in views:  # 条件判定：v not in views:，命中后进入对应处理分支
                views.append(v) # 调用 append：追加条目到集合
    elif element_type == "axiom":  # 条件判定：本体要素类型、公理要素，命中后进入对应处理分支
        for v in ("AV-1", "AV-2"):  # 遍历处理：v in ("AV-1", "AV-2"):，逐项执行下方逻辑
            if v not in views:  # 条件判定：v not in views:，命中后进入对应处理分支
                views.append(v) # 调用 append：追加条目到集合
    elif element_type == "function":  # 条件判定：本体要素类型、函数要素，命中后进入对应处理分支
        for v in ("OV-6b", "OV-6c"):  # 遍历处理：v in ("OV-6b", "OV-6c"):，逐项执行下方逻辑
            if v not in views:  # 条件判定：v not in views:，命中后进入对应处理分支
                views.append(v) # 调用 append：追加条目到集合
    elif element_type == "relation":  # 条件判定：本体要素类型、关系，命中后进入对应处理分支
        for v in ("OV-3", "OV-4"):  # 遍历处理：v in ("OV-3", "OV-4"):，逐项执行下方逻辑
            if v not in views:  # 条件判定：v not in views:，命中后进入对应处理分支
                views.append(v) # 调用 append：追加条目到集合
    if "AV-2" not in views and (payload.get("standardTermCode") or element_type):  # 条件判定：本体要素类型、结构化载荷，命中后进入对应处理分支
        views.append("AV-2") # 调用 append：追加条目到集合
    if element_type:  # 条件判定：本体要素类型，命中后进入对应处理分支
        l0_row = db.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM ontology_node WHERE layer='L0' AND data_group=:g LIMIT 1"),  # 设定 本体节点表、本体层级：DM2 数据组
            {"g": dm2_group}, # 按业务契约完成当前步骤处理
        ).first() if dm2_group else None # 调用 first：执行对应业务步骤
        if l0_row and int(l0_row[0]) not in node_links:  # 条件判定：l0_row and int(l0_row[0]) not in node_links:，命中后进入对应处理分支
            node_links.append(int(l0_row[0])) # 调用 int：转换为整数

    iid = instance_repo.promote(  # 设定 iid：知识实例仓储、提升为正式知识实例
        db,  # 处理db,
        ontology_node_id=node_id,  # 设定 本体节点锚点：本体节点锚点
        label=payload.get("label") or f"候选#{result['id']}",  # 设定 中文字段标签映射：结构化载荷、结果、中文字段标签映射
        label_en=payload.get("labelEn"),  # 设定 英文标签：结构化载荷、英文标签
        layer=_classify_layer(payload.get("layer")),  # 设定 本体层级：结构化载荷、本体层级
        source_channel=result.get("source_channel") or "llm",  # 设定 抽取通道：抽取通道、结果、大模型通道
        confidence=result.get("confidence"),  # 设定 置信度：置信度、结果
        version_id=version_id,  # 接收版本归属入参，供本步骤按该维度处理
        result_id=result["id"],  # 设定 result_id：结果
        classification=classification,  # 接收密级入参，供本步骤按该维度处理
        evidence_ids=evidence_ids, # 设定 evidence_ids：保存当前步骤处理结果
        node_links=node_links, # 设定 node_links：保存当前步骤处理结果
        views=views, domains=domains, tasks=tasks,  # 设定 views：领域来源集合
        element_type=element_type,  # 接收本体要素类型入参，供本步骤按该维度处理
    )
    # 生命周期自动跟踪：candidate（review_status=pending 候选）
    lifecycle_service.track_candidate(
        db, "instance", iid, meta={"autoTracked": True, "fromResult": result["id"]}  # 设定 知识实例：结果
    )
    return iid # 返回当前计算或渲染结果


def decide(db: Session, *, target_type: str, target_id: int, decision: str,  # 定义 decide：关系终点
           note: str | None, user_id: int, user_name: str,  # 处理操作人名称、操作人标识
           max_clearance: int, changes: dict | None = None) -> dict:  # 设定 最高密级权限：最高密级权限
    """复核决策：approved/rejected；approved 提升实例；全程审计。"""
    if target_type not in VALID_TARGETS:  # 条件判定：target_type not in VALID_TARGETS:，命中后进入对应处理分支
        raise BadRequestError(f"不支持的复核目标: {target_type}")  # 抛出异常：BadRequestError(f"不支持的复核目标: {target_type}")，中止当前流程并向上层传播
    if decision not in ("approved", "rejected"):  # 条件判定：decision not in ("approved", "rejected"):，命中后进入对应处理分支
        raise BadRequestError("decision 必须是 approved 或 rejected")  # 抛出异常：BadRequestError("decision 必须是 approved 或 rejected"，中止当前流程并向上层传播

    queue = review_repo.get_queue_by_target(db, target_type, target_id)  # 设定 queue：关系终点
    if not queue:  # 条件判定：not queue:，命中后进入对应处理分支
        raise NotFoundError("复核项不存在")  # 抛出异常：NotFoundError("复核项不存在")，中止当前流程并向上层传播
    if queue["classification"] > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
    if queue["status"] == "done":  # 条件判定：状态，命中后进入对应处理分支
        raise ConflictError("该复核项已处理")  # 抛出异常：ConflictError("该复核项已处理")，中止当前流程并向上层传播

    before = {"target_type": target_type, "target_id": target_id,  # 设定 before：关系终点
              "status": queue["status"]}  # 处理状态
    after: dict = {"decision": decision, "note": note} # 接口入参 after，由调用方按契约传入

    if target_type == "extraction_result" and decision == "approved":  # 条件判定：抽取候选结果表，命中后进入对应处理分支
        result = _get_result(db, target_id)  # 设定 结果：关系终点
        if not result:  # 条件判定：结果，命中后进入对应处理分支
            raise NotFoundError("候选不存在")  # 抛出异常：NotFoundError("候选不存在")，中止当前流程并向上层传播
        if not result.get("conforms"):  # 条件判定：七要素合规校验、结果，命中后进入对应处理分支
            raise ConflictError("契约校验未通过的候选不可采纳")  # 抛出异常：ConflictError("契约校验未通过的候选不可采纳")，中止当前流程并向上层传播
        ev_ids = _get_evidence_ids(db, target_id)  # 设定 ev_ids：关系终点
        if not ev_ids:  # 条件判定：not ev_ids:，命中后进入对应处理分支
            raise ConflictError("无证据锚点的候选不可提升为实例")  # 抛出异常：ConflictError("无证据锚点的候选不可提升为实例")，中止当前流程并向上层传播
        # 复核中发现冲突（多源不一致）：建 conflict_report，保持 pending
        conflict = detect_conflict(db, result, ev_ids)
        if conflict:  # 条件判定：冲突检测，命中后进入对应处理分支
            lifecycle_repo.insert_conflict( # 调用 insert_conflict：执行对应业务步骤
                db, conflict_type=conflict["type"], subject=conflict["subject"], # 传入或设定 对应字段：冲突检测
                source_a=conflict["source_a"], source_b=conflict["source_b"],  # 设定 source_a：冲突检测
                difference=conflict["difference"], suggestion=conflict["suggestion"],  # 设定 difference：冲突检测
                classification=queue["classification"],  # 接收密级入参，供本步骤按该维度处理
            )
            audit_service.record(db, user_id, user_name, "review_conflict", target_type,  # 记录审计：审计服务、操作人名称、操作人标识
                                 resource_id=str(target_id), before=before,  # 设定 resource_id：关系终点
                                 after={"reason": "conflict_detected"}, # 设定 after：保存当前步骤处理结果
                                 clearance=queue["classification"])  # 设定 密级权限：密级
            return {"decision": "pending", "reason": "conflict_detected", # 返回当前计算或渲染结果
                    "message": "发现冲突，候选保持待复核"} # 映射 message → 发现冲突，候选保持待复核，用于筛选与中文展示

        iid = promote_result(db, result, classification=queue["classification"],  # 设定 iid：密级、结果
                             version_id=_infer_version_id(db, result))  # 设定 版本归属：结果
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("UPDATE extraction_result SET review_status='approved' WHERE id=:id"),  # 设定 抽取候选结果表、复核状态：抽取候选结果表、复核状态
            {"id": target_id},  # 处理关系终点
        )
        after["instance_id"] = iid # 传入或设定 对应字段：按业务契约赋值
        # 复核 approved -> 实例生命周期 approved + published_at
        lifecycle_service.on_review_approved(db, "instance", iid,
                                              reviewer_id=user_id)  # 设定 复核人标识：操作人标识
        instance_repo.set_lifecycle_state(db, iid, "approved")  # 执行调用：知识实例仓储

    elif decision == "rejected":  # 条件判定：f decision == "rejected":，命中后进入对应处理分支
        if target_type == "extraction_result":  # 条件判定：抽取候选结果表，命中后进入对应处理分支
            db.execute(  # 执行数据库：按业务条件操作真实数据
                text("UPDATE extraction_result SET review_status='rejected' WHERE id=:id"),  # 设定 抽取候选结果表、复核状态：抽取候选结果表、复核状态
                {"id": target_id},  # 处理关系终点
            )
        elif target_type == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
            inst = instance_repo.get_instance(db, target_id)  # 设定 inst：知识实例仓储、关系终点
            if not inst:  # 条件判定：not inst:，命中后进入对应处理分支
                raise NotFoundError("实例不存在")  # 抛出异常：NotFoundError("实例不存在")，中止当前流程并向上层传播
            if inst["classification"] > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
                raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
            instance_repo.set_lifecycle_state(db, target_id, "retracted")  # 执行调用：知识实例仓储、关系终点
            lifecycle_service.on_review_rejected(db, "instance", target_id)  # 执行调用：生命周期服务、关系终点、知识实例

    review_repo.insert_decision( # 调用 insert_decision：执行对应业务步骤
        db, queue_id=queue["id"], target_type=target_type, target_id=target_id,  # 设定 db, queue_id：关系终点
        decision=decision, reviewer_id=user_id, note=note,  # 设定 decision：复核人标识、操作人标识
        before=before, after=after, # 设定 before：保存当前步骤处理结果
    )
    review_repo.mark_queue(db, queue["id"], "done", claim_by=user_id) # 传入或设定 对应字段：操作人标识
    audit_service.record(db, user_id, user_name, "review_decision", target_type,  # 记录审计：审计服务、操作人名称、操作人标识
                         resource_id=str(target_id), before=before, after=after,  # 设定 resource_id：关系终点
                         clearance=queue["classification"])  # 设定 密级权限：密级
    return after # 返回当前计算或渲染结果


def detect_conflict(db: Session, result: dict, evidence_ids: list[int]) -> dict | None:  # 定义 detect_conflict：结果
    """冲突检测【设计】：同一段落出现语义相近但标签不同的 approved 候选 -> 冲突。"""
    payload = json.loads(result.get("payload_json") or "{}")  # 设定 结构化载荷：结果
    label = (payload.get("label") or "").strip()  # 设定 中文字段标签映射：结构化载荷、中文字段标签映射
    para_id = result.get("para_id")  # 设定 para_id：结果
    if not label or not para_id:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    # 找同段落、已 approved、标签相同但本体节点不同的候选
    rows = db.execute(
        text(  # 处理text(
            "SELECT r.id, r.payload_json FROM extraction_result r "  # 处理抽取候选结果表
            "WHERE r.para_id=:p AND r.review_status='approved' AND r.id<>:me" # 传入或设定 对应字段：复核状态
        ),
        {"p": para_id, "me": result["id"]},  # 处理结果
    ).all()  # 执行调用：).all()
    for other_id, other_json in rows:  # 遍历处理：other_id, other_json in rows:，逐项执行下方逻辑
        other = json.loads(other_json or "{}") # 调用 loads：解析 JSON 文本为对象
        if (other.get("label") or "").strip() == label:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
            if other.get("ontology_node_id") != payload.get("ontology_node_id"):  # 条件判定：本体节点锚点、结构化载荷，命中后进入对应处理分支
                return { # 返回当前计算或渲染结果
                    "type": "label_node_mismatch", # 映射 type → label_node_mismatch，用于筛选与中文展示
                    "subject": label,  # 处理中文字段标签映射
                    "source_a": f"result#{result['id']}",  # 处理结果
                    "source_b": f"result#{other_id}",  # 处理结果
                    "difference": "同段落同标签归属不同本体节点", # 映射 difference → 同段落同标签归属不同本体节点，用于筛选与中文展示
                    "suggestion": "人工裁决归属，优先保留已 approved 版本", # 映射 suggestion → 人工裁决归属，优先保留已 approved 版本，用于筛选与中文展示
                }
    return None # 返回当前计算或渲染结果

"""实例服务（M4）：四维归属查询、详情、人工校正（写审计）。

四维：本体节点（nodeLinks）/ 证据（evidence）/ 视图（views）/ 领域任务（domains+tasks）。
无值维在 DTO 中以空数组呈现，前端标"待定"。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from sqlalchemy import text  # 执行受控 SQL（批量读取领域归属）
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import ForbiddenError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service  # 引入 app.domain.services：审计服务
from app.infrastructure.repositories import instance_repo, lifecycle_repo  # 引入 app.infrastructure.repositories：知识实例仓储


def detail(db: Session, iid: int, max_clearance: int) -> dict:  # 定义 detail：最高密级权限
    """实例详情（四维归属 + 生命周期 + 密级过滤）。"""
    inst = instance_repo.get_instance(db, iid)  # 设定 inst：知识实例仓储
    if not inst:  # 条件判定：not inst:，命中后进入对应处理分支
        raise NotFoundError("实例不存在")  # 抛出异常：NotFoundError("实例不存在")，中止当前流程并向上层传播
    if inst["classification"] > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
    dims = instance_repo.get_dimensions(db, iid)  # 设定 dims：知识实例仓储
    lc = lifecycle_repo.get(db, "instance", iid)  # 设定 lc：知识实例
    return { # 返回当前计算或渲染结果
        "id": inst["id"], # 映射 id → inst["id"]，用于筛选与中文展示
        "label": inst["label"],  # 处理中文字段标签映射
        "labelEn": inst.get("label_en"),  # 处理英文标签
        "ontologyNodeId": inst["ontology_node_id"],  # 处理本体节点锚点
        "layer": inst["layer"],  # 处理本体层级
        "sourceChannel": inst["source_channel"],  # 处理抽取通道
        "confidence": inst["confidence"],  # 处理置信度
        "reviewStatus": inst["review_status"],  # 处理复核状态
        "classification": inst["classification"],  # 处理密级
        "lifecycleState": inst["lifecycle_state"], # 映射 lifecycleState → inst["lifecycle_state"]，用于筛选与中文展示
        "versionId": inst["version_id"],  # 处理版本归属、版本标识
        "resultId": inst["result_id"],  # 处理候选结果标识
        **dims,  # 处理**dims,
        "lifecycle": (lc or {}).get("knowledge_status"), # 映射 lifecycle → (lc or {}).get("knowledge_status")，用于筛选与中文展示
        "publishedAt": (lc or {}).get("published_at"), # 映射 publishedAt → (lc or {}).get("published_at")，用于筛选与中文展示
    }


def search(db: Session, *, max_clearance: int, view_code: str | None,  # 定义 search：最高密级权限、DoDAF 视图码
           node_id: int | None, domain_group: str | None, task_code: str | None,  # 处理ART 任务码
           q: str | None, review_status: str | None, lifecycle_state: str | None,  # 处理复核状态
           document_id: int | None = None, version_id: int | None = None,  # 设定 文档归属：版本归属
           page: int, limit: int) -> dict:  # 处理分页上限、页码
    rows, total = instance_repo.search(  # 设定 总条数：知识实例仓储
        db, max_clearance=max_clearance, view_code=view_code, node_id=node_id,  # 设定 最高密级权限：最高密级权限、DoDAF 视图码
        domain_group=domain_group, task_code=task_code, q=q,  # 设定 domain_group：ART 任务码
        review_status=review_status, lifecycle_state=lifecycle_state,  # 接收复核状态入参，供本步骤按该维度处理
        document_id=document_id, version_id=version_id,  # 设定 文档归属：文档归属、版本归属
        limit=limit, offset=max(0, (page - 1) * limit),  # 设定 分页上限：偏移量、分页上限、页码
    )
    # M44：批量读取领域维，供列表页按「中文数据组 · English 原文」兜底展示
    ids = [int(r["id"]) for r in rows]  # 当前页实例 ID
    dom_map: dict[int, str] = {}  # 实例 ID → 首个领域组
    if ids:  # 有数据时批量查询
        marks = ",".join(f":d{i}" for i in range(len(ids)))  # 参数占位
        for iid, dg in db.execute(text(  # 批量读取领域归属
            f"SELECT instance_id, domain_group FROM instance_domain WHERE instance_id IN ({marks})"
        ), {f"d{i}": v for i, v in enumerate(ids)}).all():  # 逐行
            dom_map.setdefault(int(iid), str(dg))  # 取首个领域组
    return { # 返回当前计算或渲染结果
        "items": [{  # 处理数据条目
            "id": r["id"], "label": r["label"], "labelEn": r.get("label_en"),  # 处理英文标签、中文字段标签映射
            "domain": dom_map.get(int(r["id"])),  # M44：权威数据组，供双语兜底
            "ontologyNodeId": r["ontology_node_id"], "layer": r["layer"],  # 处理本体节点锚点、本体层级
            "sourceChannel": r["source_channel"], "confidence": r["confidence"],  # 处理抽取通道、置信度
            "reviewStatus": r["review_status"], "classification": r["classification"],  # 处理密级、复核状态
            "lifecycleState": r["lifecycle_state"], # 映射 lifecycleState → r["lifecycle_state"]，用于筛选与中文展示
            "documentId": r.get("document_id"), "documentTitle": r.get("document_title"),  # 处理文档归属、文档标识
        } for r in rows], # 按业务契约完成当前步骤处理
        "total": total, "page": page, "limit": limit,  # 处理总条数、分页上限、页码
    }


def patch_dimensions(db: Session, iid: int, *, user_id: int, user_name: str,  # 定义 patch_dimensions：操作人名称、操作人标识
                     max_clearance: int, node_links: list[int] | None,  # 处理最高密级权限
                     views: list[str] | None, domains: list[str] | None,  # 处理领域来源集合
                     tasks: list[str] | None, classification: int | None,  # 处理密级
                     label: str | None = None, label_en: str | None = None) -> dict:  # 设定 中文字段标签映射：英文标签
    """人工覆盖四维归属（写审计 + 密级守卫）。"""
    inst = instance_repo.get_instance(db, iid)  # 设定 inst：知识实例仓储
    if not inst:  # 条件判定：not inst:，命中后进入对应处理分支
        raise NotFoundError("实例不存在")  # 抛出异常：NotFoundError("实例不存在")，中止当前流程并向上层传播
    if inst["classification"] > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
    if classification is not None and classification > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise ForbiddenError("无权限提升密级")  # 抛出异常：ForbiddenError("无权限提升密级")，中止当前流程并向上层传播
    before = instance_repo.get_dimensions(db, iid)  # 设定 before：知识实例仓储
    before["classification"] = inst["classification"]  # 接收密级入参，供本步骤按该维度处理
    if label is not None and not any("\u4e00" <= ch <= "\u9fff" for ch in label):  # 条件判定：中文字段标签映射，命中后进入对应处理分支
        from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise BadRequestError("实例主名称必须使用中文，英文名请填写在英文名称字段")  # 抛出异常：BadRequestError("实例主名称必须使用中文，英文名请填写在英文名称字段")，中止当前流程并向上层传播
    before["label"] = inst["label"]  # 接收中文字段标签映射入参，供本步骤按该维度处理
    before["labelEn"] = inst.get("label_en")  # 接收英文标签入参，供本步骤按该维度处理
    instance_repo.patch_dimensions(  # 处理知识实例仓储
        db, iid, node_links=node_links, views=views, domains=domains, # 传入或设定 对应字段：领域来源集合
        tasks=tasks, classification=classification, label=label, label_en=label_en,  # 设定 tasks：密级、英文标签、中文字段标签映射
    )
    after = instance_repo.get_dimensions(db, iid)  # 设定 after：知识实例仓储
    after["classification"] = classification if classification is not None else inst["classification"]  # 接收密级入参，供本步骤按该维度处理
    updated_inst = instance_repo.get_instance(db, iid) or inst  # 设定 updated_inst：知识实例仓储
    after["label"] = updated_inst["label"]  # 接收中文字段标签映射入参，供本步骤按该维度处理
    after["labelEn"] = updated_inst.get("label_en")  # 接收英文标签入参，供本步骤按该维度处理
    audit_service.record(db, user_id, user_name, "instance_patch", "instance",  # 记录审计：审计服务、操作人名称、知识实例、操作人标识
                         resource_id=str(iid), before=before, after=after) # 调用 str：转换为字符串
    return detail(db, iid, max_clearance)  # 返回最高密级权限，作为本步骤输出

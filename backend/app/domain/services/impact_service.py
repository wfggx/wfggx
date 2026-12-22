"""影响分析服务（M6 §5）：闭包 + 实例关联 + 视图投影，密级贯穿全程。

输入 targetType(instance/view/ontology_node)+targetId+depth(1~5)；
输出受影响实例/视图、节点边子图、影响深度。depth>5 -> 40000。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, ForbiddenError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.infrastructure.repositories import impact_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

MAX_NODES = 500 # 定义模块级常量 MAX_NODES，约束处理边界
MAX_INSTANCES = 500 # 定义模块级常量 MAX_INSTANCES，约束处理边界


def analyze(db: Session, *, target_type: str, target_id: int, depth: int,  # 定义 analyze：关系终点
            max_clearance: int, created_by: int | None) -> dict:  # 处理最高密级权限
    if target_type not in ("instance", "view", "ontology_node"):  # 条件判定：本体节点表、知识实例、视图，命中后进入对应处理分支
        raise BadRequestError("targetType 须为 instance/view/ontology_node")  # 抛出异常：本体节点表、知识实例、视图，中止当前流程并向上层传播
    if not (1 <= depth <= 5):  # 条件判定：not (1 <= depth <= 5):，命中后进入对应处理分支
        raise BadRequestError("depth 须在 1~5")  # 抛出异常：BadRequestError("depth 须在 1~5")，中止当前流程并向上层传播

    seed_nodes: list[int] = [] # 接口入参 seed_nodes，由调用方按契约传入
    target_view: str | None = None # 接口入参 target_view，由调用方按契约传入
    if target_type == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
        inst = impact_repo.get_instance(db, target_id)  # 设定 inst：关系终点
        if not inst:  # 条件判定：not inst:，命中后进入对应处理分支
            raise NotFoundError("实例不存在")  # 抛出异常：NotFoundError("实例不存在")，中止当前流程并向上层传播
        if inst["classification"] > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
            raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
        seed_nodes = impact_repo.instance_nodes(db, target_id)  # 设定 seed_nodes：关系终点
    elif target_type == "ontology_node":  # 条件判定：本体节点表，命中后进入对应处理分支
        exists = db.execute( # 调用 execute：执行数据库语句
            text("SELECT 1 FROM ontology_node WHERE id=:i"), {"i": target_id}  # 设定 本体节点表：关系终点
        ).first() # 调用 first：执行对应业务步骤
        if not exists:  # 条件判定：not exists:，命中后进入对应处理分支
            raise NotFoundError("本体节点不存在")  # 抛出异常：NotFoundError("本体节点不存在")，中止当前流程并向上层传播
        seed_nodes = [target_id]  # 设定 seed_nodes：关系终点
    else:  # view
        view = impact_repo.get_view_id(db, target_id)  # 设定 视图：关系终点
        if not view:  # 条件判定：视图，命中后进入对应处理分支
            raise NotFoundError("视图不存在")  # 抛出异常：NotFoundError("视图不存在")，中止当前流程并向上层传播
        target_view = view["code"]  # 设定 target_view：编码、视图
        rows = db.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                "SELECT DISTINCT i.id FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "  # 设定 知识实例：知识实例
                "WHERE iv.view_code=:c AND i.classification <= :mc AND i.deleted_at IS NULL"  # 设定 DoDAF 视图码：密级、软删除时间
            ),
            {"c": target_view, "mc": max_clearance},  # 处理最高密级权限
        ).scalars().all() # 调用 all：执行对应业务步骤
        for iid in rows:  # 遍历处理：iid in rows:，逐项执行下方逻辑
            seed_nodes.extend(impact_repo.instance_nodes(db, iid)) # 调用 instance_nodes：执行对应业务步骤
        seed_nodes = list(dict.fromkeys(seed_nodes)) # 调用 fromkeys：执行对应业务步骤

    # 闭包展开：每个种子节点取祖先/后代到 depth
    nodes: dict[int, dict] = {}
    for sn in seed_nodes:  # 遍历处理：sn in seed_nodes:，逐项执行下方逻辑
        for n in impact_repo.closure_nodes(db, sn, depth):  # 遍历处理：n in impact_repo.closure_nodes(db, sn, depth，逐项执行下方逻辑
            nodes.setdefault(n["nid"], n) # 调用 setdefault：执行对应业务步骤
    node_ids = list(nodes.keys()) # 调用 keys：执行对应业务步骤

    truncated = False # 设定 truncated：保存当前步骤处理结果
    instances = impact_repo.instances_for_nodes(db, node_ids, max_clearance)  # 设定 instances：最高密级权限
    if len(instances) > MAX_INSTANCES:  # 条件判定：len(instances) > MAX_INSTANCES:，命中后进入对应处理分支
        instances = instances[:MAX_INSTANCES] # 设定 instances：保存当前步骤处理结果
        truncated = True # 设定 truncated：保存当前步骤处理结果
    instance_ids = [x["id"] for x in instances] # 设定 instance_ids：保存当前步骤处理结果

    views = impact_repo.views_for_instances(db, instance_ids) # 调用 views_for_instances：执行对应业务步骤
    if target_view:  # 条件判定：target_view:，命中后进入对应处理分支
        views = sorted(set(views) | {target_view}) # 调用 set：设定字段值

    edges = impact_repo.edges_for_nodes(db, node_ids) # 调用 edges_for_nodes：执行对应业务步骤
    node_list = list(nodes.values()) # 调用 values：执行对应业务步骤
    if len(node_list) > MAX_NODES:  # 条件判定：len(node_list) > MAX_NODES:，命中后进入对应处理分支
        node_list = node_list[:MAX_NODES] # 设定 node_list：保存当前步骤处理结果
        truncated = True # 设定 truncated：保存当前步骤处理结果

    result = {  # 设定 结果：结果
        "affectedInstanceIds": instance_ids, # 映射 affectedInstanceIds → instance_ids，用于筛选与中文展示
        "affectedViews": views, # 映射 affectedViews → views，用于筛选与中文展示
        "nodes": node_list, # 映射 nodes → node_list，用于筛选与中文展示
        "edges": edges, # 映射 edges → edges，用于筛选与中文展示
        "depth": depth, # 映射 depth → depth，用于筛选与中文展示
        "truncated": truncated, # 映射 truncated → truncated，用于筛选与中文展示
    }
    aid = impact_repo.save(db, target_type=target_type, target_id=target_id,  # 设定 aid：关系终点
                           depth=depth, result=result, created_by=created_by)  # 设定 depth：结果
    return { # 返回当前计算或渲染结果
        "analysisId": aid, # 映射 analysisId → aid，用于筛选与中文展示
        "affectedInstances": len(instance_ids), # 映射 affectedInstances → len(instance_ids)，用于筛选与中文展示
        "affectedViews": views, # 映射 affectedViews → views，用于筛选与中文展示
        "nodes": node_list, # 映射 nodes → node_list，用于筛选与中文展示
        "edges": edges, # 映射 edges → edges，用于筛选与中文展示
        "depth": depth, # 映射 depth → depth，用于筛选与中文展示
        "truncated": truncated, # 映射 truncated → truncated，用于筛选与中文展示
    }

"""影响分析服务（M6 §5）：闭包 + 实例关联 + 视图投影，密级贯穿全程。

输入 targetType(instance/view/ontology_node)+targetId+depth(1~5)；
输出受影响实例/视图、节点边子图、影响深度。depth>5 -> 40000。
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ForbiddenError, NotFoundError
from app.infrastructure.repositories import impact_repo

MAX_NODES = 500
MAX_INSTANCES = 500


def analyze(db: Session, *, target_type: str, target_id: int, depth: int,
            max_clearance: int, created_by: int | None) -> dict:
    if target_type not in ("instance", "view", "ontology_node"):
        raise BadRequestError("targetType 须为 instance/view/ontology_node")
    if not (1 <= depth <= 5):
        raise BadRequestError("depth 须在 1~5")

    seed_nodes: list[int] = []
    target_view: str | None = None
    if target_type == "instance":
        inst = impact_repo.get_instance(db, target_id)
        if not inst:
            raise NotFoundError("实例不存在")
        if inst["classification"] > max_clearance:
            raise ForbiddenError("无权限")
        seed_nodes = impact_repo.instance_nodes(db, target_id)
    elif target_type == "ontology_node":
        exists = db.execute(
            text("SELECT 1 FROM ontology_node WHERE id=:i"), {"i": target_id}
        ).first()
        if not exists:
            raise NotFoundError("本体节点不存在")
        seed_nodes = [target_id]
    else:  # view
        view = impact_repo.get_view_id(db, target_id)
        if not view:
            raise NotFoundError("视图不存在")
        target_view = view["code"]
        rows = db.execute(
            text(
                "SELECT DISTINCT i.id FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "
                "WHERE iv.view_code=:c AND i.classification <= :mc AND i.deleted_at IS NULL"
            ),
            {"c": target_view, "mc": max_clearance},
        ).scalars().all()
        for iid in rows:
            seed_nodes.extend(impact_repo.instance_nodes(db, iid))
        seed_nodes = list(dict.fromkeys(seed_nodes))

    # 闭包展开：每个种子节点取祖先/后代到 depth
    nodes: dict[int, dict] = {}
    for sn in seed_nodes:
        for n in impact_repo.closure_nodes(db, sn, depth):
            nodes.setdefault(n["nid"], n)
    node_ids = list(nodes.keys())

    truncated = False
    instances = impact_repo.instances_for_nodes(db, node_ids, max_clearance)
    if len(instances) > MAX_INSTANCES:
        instances = instances[:MAX_INSTANCES]
        truncated = True
    instance_ids = [x["id"] for x in instances]

    views = impact_repo.views_for_instances(db, instance_ids)
    if target_view:
        views = sorted(set(views) | {target_view})

    edges = impact_repo.edges_for_nodes(db, node_ids)
    node_list = list(nodes.values())
    if len(node_list) > MAX_NODES:
        node_list = node_list[:MAX_NODES]
        truncated = True

    result = {
        "affectedInstanceIds": instance_ids,
        "affectedViews": views,
        "nodes": node_list,
        "edges": edges,
        "depth": depth,
        "truncated": truncated,
    }
    aid = impact_repo.save(db, target_type=target_type, target_id=target_id,
                           depth=depth, result=result, created_by=created_by)
    return {
        "analysisId": aid,
        "affectedInstances": len(instance_ids),
        "affectedViews": views,
        "nodes": node_list,
        "edges": edges,
        "depth": depth,
        "truncated": truncated,
    }

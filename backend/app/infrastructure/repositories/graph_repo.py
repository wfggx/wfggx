"""全要素语义网仓储：全图构建 / 子图裁剪 / 单点邻居。

图构建逻辑（节点/边装配）委托给 graph_builder，本模块只负责查询裁剪与组装入口。
"""
from __future__ import annotations

from collections import deque
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.repositories import graph_builder as gb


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
               task_code: str | None = None, max_tasks: int = 120,
               include_weak: bool = False, document_id: int | None = None) -> dict:
    """返回全要素语义网：基础本体 + 任务领域本体 + 知识实例 + 术语，按业务领域边界裁剪。"""
    domain_ids = _build_domain_set(db, domain)
    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    # 0) 任务领域本体节点（ART 任务清单）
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
    task_ids = gb.add_task_nodes(nodes, task_rows)
    gb.add_task_hierarchy_edges(edges, task_rows, task_ids)

    # 1) 本体节点 + 本体边（含实现状态）
    gb.add_ontology_nodes(nodes, db.execute(text("SELECT * FROM ontology_node")).mappings().all())
    oedges = db.execute(
        text("SELECT source_id,target_id,relation_code,impl_status FROM ontology_edge "
             "WHERE relation_code NOT IN ('TASK_SUBTASK','TASK_FOUNDATION')")
    ).mappings().all()
    gb.add_ontology_edges(edges, oedges)

    # 1.1) 任务 → 基础本体映射边（必须在本体节点加载后构造）
    if task_ids:
        tmap = db.execute(text(
            "SELECT n.code,e.source_id,e.target_id FROM ontology_edge e "
            "JOIN ontology_node n ON n.id=e.source_id WHERE e.relation_code='TASK_FOUNDATION'"
        )).all()
        gb.add_task_foundation_edges(edges, tmap, task_ids, nodes)

    # 2) 知识实例节点（密级过滤 + 领域/视图/关键词裁剪）
    where = ["i.classification <= :mc", "i.deleted_at IS NULL"]
    params: dict[str, Any] = {"mc": max_clearance}
    if view_code:
        where.append("i.id IN (SELECT instance_id FROM instance_view WHERE view_code=:vc)")
        params["vc"] = view_code
    if document_id:
        where.append("i.version_id IN (SELECT id FROM document_version WHERE document_id=:did)")
        params["did"] = document_id
    if layer:
        where.append("i.layer=:ly"); params["ly"] = layer
    if keyword:
        where.append("i.label LIKE :kw"); params["kw"] = f"%{keyword}%"
    if task_code:
        where.append("i.id IN (SELECT instance_id FROM instance_task WHERE task_code LIKE :tc)")
        params["tc"] = f"{task_code}%"
    inst_rows = db.execute(
        text(
            f"SELECT i.*, dv.document_id AS document_id, d.title AS document_title, "
            f"dv.version_no AS version_no FROM instance i "
            f"LEFT JOIN document_version dv ON dv.id=i.version_id "
            f"LEFT JOIN document d ON d.id=dv.document_id "
            f"WHERE {' AND '.join(where)} ORDER BY i.id LIMIT :lim"
        ),
        {**params, "lim": max_nodes},
    ).mappings().all()
    visible_inst = {r["id"] for r in inst_rows}
    if domain_ids is not None:
        visible_inst &= domain_ids
    gb.add_instance_nodes(nodes, inst_rows, visible_inst)

    # 3~4.1) 实例相关边
    gb.add_instance_edges(db, edges, nodes, visible_inst, include_weak=include_weak)

    # 5) 术语节点 + realizes 边
    term_rows = db.execute(
        text("SELECT t.id, t.canonical, t.domain, l.ontology_node_id "
             "FROM term_ontology_link l JOIN term t ON t.id=l.term_id "
             "WHERE t.deleted_at IS NULL")
    ).all()
    gb.add_term_nodes(nodes, edges, term_rows)

    # 领域视图清单（供裁剪）
    domains = [r[0] for r in db.execute(
        text("SELECT DISTINCT domain_group FROM instance_domain WHERE domain_group IS NOT NULL "
             "ORDER BY domain_group")
    ).all()]

    uniq = gb.dedupe_edges(edges)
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


def graph_documents(db: Session, *, max_clearance: int) -> list[dict]:
    """图谱中出现的条令/文档清单（含各自实例数），供前端按文档筛选。"""
    rows = db.execute(
        text(
            "SELECT d.id AS document_id, d.title AS document_title, "
            "COUNT(i.id) AS instance_count "
            "FROM instance i "
            "JOIN document_version dv ON dv.id=i.version_id "
            "JOIN document d ON d.id=dv.document_id "
            "WHERE i.deleted_at IS NULL AND i.classification <= :mc "
            "AND d.deleted_at IS NULL "
            "GROUP BY d.id, d.title ORDER BY instance_count DESC, d.id"
        ),
        {"mc": max_clearance},
    ).mappings().all()
    return [
        {"documentId": r["document_id"], "documentTitle": r["document_title"],
         "instanceCount": r["instance_count"]}
        for r in rows
    ]


def graph_subgraph(db: Session, *, node_key: str, hops: int,
                   relations: list[str] | None, max_clearance: int,
                   max_nodes: int = 600, max_tasks: int = 500) -> dict:
    """按起点、跳数和链路类型裁剪子图，用于图谱多样式展示。"""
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

    if kind == "task":
        neighbor_ids = gb.task_neighbors(db, ref_id, detail)
    elif kind == "instance":
        neighbor_ids = gb.instance_neighbors(db, ref_id, max_clearance, detail)
    elif kind == "term":
        neighbor_ids = gb.term_neighbors(db, ref_id, detail)
    else:
        neighbor_ids = gb.ontology_neighbors(db, ref_id, max_clearance, detail)

    detail["neighborIds"] = neighbor_ids
    detail["nodeKey"] = node_key
    return detail

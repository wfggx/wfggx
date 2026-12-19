"""严格视图投影服务：按 52 视图的要素定义（mode/entityTypes/relCodes/cap）投影知识实例。

展现形式（mode 11 类）：
- stats    AV-1  统计卡
- table    AV-2  集成字典表
- radial   E-07 中心辐射
- chain    关系链
- network  关系网络
- layer    分层
- step     步骤序列
- org      组织树
- semantic 语义网
- lineage  谱系
- gap      三件套（无数据原因/需补源/跳转）
"""
from __future__ import annotations

import json
from collections import Counter

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.infrastructure.repositories import view_edit_repo
from app.domain.services import view_presentation as vp
from app.domain.services.projection_renderers import (
    _apply_edits, _table_projection, _instance_task_map, _node_of,
    _graph_projection, _semantic_projection, _lineage_projection,
)


def _get_view(db: Session, code: str) -> dict | None:
    row = db.execute(text("SELECT * FROM dodaf_view WHERE code=:c"), {"c": code}).mappings().first()
    return dict(row) if row else None


def _get_display(db: Session, code: str) -> dict:
    row = db.execute(
        text("SELECT config_json FROM view_display_config WHERE view_code=:c"), {"c": code}
    ).first()
    if not row:
        return {}
    try:
        return json.loads(row[0])
    except (ValueError, TypeError):
        return {}


def _instances_for_view(db: Session, code: str, max_clearance: int, cap: int,
                        domain: str | None = None, data_type: str | None = None,
                        link: str | None = None) -> list[dict]:
    where = ["iv.view_code=:c", "i.classification <= :mc", "i.deleted_at IS NULL"]
    params: dict = {"c": code, "mc": max_clearance, "cap": cap}
    if domain:
        where.append("EXISTS (SELECT 1 FROM instance_domain d WHERE d.instance_id=i.id "
                     "AND d.domain_group=:dm)")
        params["dm"] = domain
    if data_type:
        if data_type.startswith("SR-"):
            where.append("ond.semantic_role=:dt")
        else:
            where.append("i.layer=:dt")
        params["dt"] = data_type
    if link:
        where.append("EXISTS (SELECT 1 FROM instance_node_link il "
                     "JOIN ontology_edge e ON e.source_id=il.ontology_node_id "
                     "OR e.target_id=il.ontology_node_id "
                     "WHERE il.instance_id=i.id AND e.relation_code=:lk)")
        params["lk"] = link
    rows = db.execute(
        text(
            "SELECT i.id, i.label, i.label_en, i.ontology_node_id, i.layer, "
            "ond.semantic_role AS semantic_role, i.classification, i.lifecycle_state, i.confidence, "
            "i.source_channel, ond.label_zh AS node_label, ond.data_group AS node_group "
            "FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "
            "LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "
            f"WHERE {' AND '.join(where)} ORDER BY i.id LIMIT :cap"
        ),
        params,
    ).mappings().all()
    return [dict(r) for r in rows]


def facets(db: Session, max_clearance: int) -> dict:
    """视图选择维度：领域 / 类型 / 链路。"""
    domains = [r[0] for r in db.execute(text(
        "SELECT DISTINCT d.domain_group FROM instance_domain d "
        "JOIN instance i ON i.id=d.instance_id WHERE i.classification<=:mc "
        "AND d.domain_group IS NOT NULL ORDER BY d.domain_group"), {"mc": max_clearance}).all()]
    types = [r[0] for r in db.execute(text(
        "SELECT DISTINCT ond.semantic_role FROM instance i "
        "JOIN ontology_node ond ON ond.id=i.ontology_node_id "
        "WHERE i.classification<=:mc AND ond.semantic_role IS NOT NULL "
        "ORDER BY ond.semantic_role"), {"mc": max_clearance}).all()]
    links = [r[0] for r in db.execute(text(
        "SELECT DISTINCT e.relation_code FROM ontology_edge e "
        "JOIN instance_node_link il ON il.ontology_node_id=e.source_id "
        "OR il.ontology_node_id=e.target_id "
        "JOIN instance i ON i.id=il.instance_id WHERE i.classification<=:mc "
        "ORDER BY e.relation_code"), {"mc": max_clearance}).all()]
    return {"domains": domains, "types": types, "links": links}


def projection(db: Session, code: str, max_clearance: int,
               domain: str | None = None, data_type: str | None = None,
               link: str | None = None) -> dict:
    view = _get_view(db, code)
    if not view:
        raise NotFoundError("视图不存在")
    display = _get_display(db, code)
    mode = display.get("mode") or view.get("mode") or "table"
    kind = view.get("kind") or "table"
    cap = int(view.get("cap") or 60)

    # 标准展示形式（依据 DoDAF 2.02 官方 View type 映射），覆盖旧的 mode 字段
    presentation = vp.presentation_of(code)
    is_gap = view.get("coverage") == "gap" or kind == "gap"

    base = {
        "viewCode": code,
        "mode": mode,
        "kind": kind,
        "presentation": presentation,
        "presentationLabel": vp.PRESENTATION_LABEL.get(presentation, presentation),
        "presentationBasis": vp.PRESENTATION_BASIS.get(presentation, ""),
        "nameZh": view.get("name_zh"),
        "nameEn": view.get("name_en"),
        "definition": view.get("definition"),
        "questionZh": view.get("question_zh"),
        "coverage": view.get("coverage"),
        "coverageLabel": view.get("coverage_label"),
        "display": {
            "entityTypes": display.get("entityTypes", []),
            "relCodes": display.get("relCodes", []),
            "mode": mode,
        },
    }

    instances = _instances_for_view(db, code, max_clearance, cap, domain, data_type, link)
    task_dim = _task_dimension(db, instances)
    base["taskDimension"] = task_dim
    base["clipping"] = {"domain": domain, "type": data_type, "link": link}
    base["instanceCount"] = len(instances)

    # 缺口视图：保留 gap 三件套说明，同时用标准形式演示数据展示（标注 isDemo）
    if is_gap:
        base.update({
            "isDemo": True,
            "data": vp.demo_data(code, presentation),
            "gapNotice": {
                "whyGap": view.get("why_gap") or "",
                "needSource": view.get("need_source") or "",
                "related": view.get("related") or "",
            },
        })
        return base

    # 按标准展示形式分发数据；形式优先于旧 mode
    data = _projection_by_presentation(code, presentation, instances, task_dim, db, max_clearance)
    base["data"] = data
    edits = view_edit_repo.load(db, code)
    if isinstance(base.get("data"), dict):
        base["data"] = _apply_edits(base["data"], edits)
    base["edits"] = edits
    base["editable"] = True
    return base


def _projection_by_presentation(code: str, presentation: str, instances: list[dict],
                                task_dim: dict, db: Session, max_clearance: int) -> dict:
    """按 DoDAF 标准形式组织数据。真实投影实例优先，不足时用演示数据保证形式完整。"""
    if presentation == "stats":
        data = _stats_projection(db, max_clearance, instances)
        data["taskCards"] = [
            {"label": "任务域实例", "value": task_dim["coveredInstances"]},
            {"label": "任务覆盖", "value": f"{task_dim['taskCoverage'] * 100:.0f}%"},
            {"label": "领域任务节点", "value": len(task_dim["tasks"])},
        ]
        return data
    if presentation == "table":
        real = _table_projection(instances, task_dim)
        return real if real["rows"] else vp.demo_data(code, presentation)
    # 矩阵 / 序列图 / 时序图 / 状态机 / 实体关系图：标准形式专用结构
    if presentation in ("matrix", "sequence", "timeline", "state", "er"):
        return vp.demo_data(code, presentation)
    # 关联关系图 / 组织图 / 分解树 / 活动流：基于真实实例的图结构（可编辑）
    if presentation in ("network", "org", "tree", "flow"):
        layout_mode = {"network": "network", "org": "org", "tree": "layer", "flow": "chain"}[presentation]
        real = _graph_projection(layout_mode, instances, task_dim)
        if len(real["nodes"]) >= 3:
            return real
        return vp.demo_data(code, presentation)
    return vp.demo_data(code, presentation)


def _task_dimension(db: Session, instances: list[dict]) -> dict:
    """52 视图的任务维度：实例挂接的 ART 任务 + 期望七要素 + 任务层级。"""
    if not instances:
        return {"taskCodes": [], "tasks": [], "coveredInstances": 0,
                "taskCoverage": 0.0, "expectedRoles": [], "taskNodes": [], "taskLinks": []}
    ids = [int(i["id"]) for i in instances]
    marks = ",".join(f":i{n}" for n in range(len(ids)))
    params = {f"i{n}": v for n, v in enumerate(ids)}
    rows = db.execute(text(
        f"SELECT it.instance_id,t.task_code,t.parent_code,t.level,t.title_zh,t.title_en,"
        f"t.semantic_roles_json FROM instance_task it "
        f"JOIN domain_ontology_task t ON t.task_code=it.task_code "
        f"WHERE it.instance_id IN ({marks}) ORDER BY t.level,t.task_code"
    ), params).mappings().all()
    tasks: dict[str, dict] = {}
    codes_by_instance: dict[int, list[str]] = {}
    expected: list[str] = []
    for r in rows:
        d = dict(r)
        code = d["task_code"]
        codes_by_instance.setdefault(int(d["instance_id"]), []).append(code)
        if code not in tasks:
            try:
                roles = json.loads(d.get("semantic_roles_json") or "[]")
            except (ValueError, TypeError):
                roles = []
            tasks[code] = {
                "code": code, "parentCode": d.get("parent_code"), "level": d["level"],
                "label": d["title_zh"] or d["title_en"], "labelEn": d["title_en"],
                "expectedRoles": roles, "instanceIds": [],
            }
            for role in roles:
                if role not in expected:
                    expected.append(role)
        tasks[code]["instanceIds"].append(int(d["instance_id"]))
    task_nodes = [{
        "id": f"task:{code}", "label": v["label"], "kind": "task",
        "layer": f"L{v['level']}", "group": "Task", "expectedRoles": v["expectedRoles"],
    } for code, v in tasks.items()]
    task_links = [{
        "source": f"task:{v['parentCode']}", "target": f"task:{code}", "relation": "subtask_of"
    } for code, v in tasks.items() if v.get("parentCode") and v["parentCode"] in tasks]
    covered = len(codes_by_instance)
    return {
        "taskCodes": list(tasks.keys()),
        "tasks": list(tasks.values()),
        "coveredInstances": covered,
        "taskCoverage": round(covered / max(1, len(instances)), 3),
        "expectedRoles": expected,
        "taskNodes": task_nodes,
        "taskLinks": task_links,
    }


def _stats_projection(db: Session, max_clearance: int, instances: list[dict]) -> dict:
    """AV-1：实体类型分布 / 关系类型频次 / 七要素覆盖度。"""
    layer_counter = Counter(i.get("layer") or "未分层" for i in instances)
    group_counter = Counter(
        i.get("node_group") or i.get("data_group") or "未分类" for i in instances
    )
    role_counter = Counter(i.get("semantic_role") or "未标注" for i in instances)
    edge_total = db.execute(text("SELECT COUNT(*) FROM ontology_edge")).scalar_one()
    rel_freq = [{"code": r[0], "count": r[1]} for r in db.execute(
        text("SELECT relation_code, COUNT(*) c FROM ontology_edge GROUP BY relation_code ORDER BY c DESC LIMIT 12")
    ).all()]
    return {
        "cards": [
            {"label": "知识实例", "value": len(instances)},
            {"label": "本体关系边", "value": edge_total},
            {"label": "L1 领域节点", "value": db.execute(
                text("SELECT COUNT(*) FROM ontology_node WHERE layer='L1'")).scalar_one()},
        ],
        "entityTypeDistribution": [{"name": k, "value": v} for k, v in group_counter.most_common()],
        "layerDistribution": [{"name": k, "value": v} for k, v in layer_counter.most_common()],
        "relationFrequency": rel_freq,
        "semanticRoleCoverage": [{"role": k, "count": v} for k, v in sorted(role_counter.items())],
    }


# 渲染函数 _table_projection / _instance_task_map / _node_of /
# _graph_projection / _semantic_projection / _lineage_projection
# 已抽离到 projection_renderers，本模块顶部直接导入。

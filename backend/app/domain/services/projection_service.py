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


def _instances_for_view(db: Session, code: str, max_clearance: int, cap: int) -> list[dict]:
    rows = db.execute(
        text(
            "SELECT i.id, i.label, i.ontology_node_id, i.layer, "
            "ond.semantic_role AS semantic_role, i.classification, i.lifecycle_state, i.confidence, "
            "i.source_channel, ond.label_zh AS node_label, ond.data_group AS node_group "
            "FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "
            "LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "
            "WHERE iv.view_code=:c AND i.classification <= :mc AND i.deleted_at IS NULL "
            "ORDER BY i.id LIMIT :cap"
        ),
        {"c": code, "mc": max_clearance, "cap": cap},
    ).mappings().all()
    return [dict(r) for r in rows]


def projection(db: Session, code: str, max_clearance: int) -> dict:
    view = _get_view(db, code)
    if not view:
        raise NotFoundError("视图不存在")
    display = _get_display(db, code)
    mode = display.get("mode") or view.get("mode") or "table"
    kind = view.get("kind") or "table"
    cap = int(view.get("cap") or 60)

    base = {
        "viewCode": code,
        "mode": mode,
        "kind": kind,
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

    # gap 视图：严格三件套，无数据投影
    if view.get("coverage") == "gap" or kind == "gap":
        base.update({
            "data": None,
            "gapNotice": {
                "whyGap": view.get("why_gap") or "",
                "needSource": view.get("need_source") or "",
                "related": view.get("related") or "",
            },
        })
        return base

    instances = _instances_for_view(db, code, max_clearance, cap)

    if mode == "stats":
        base["data"] = _stats_projection(db, max_clearance, instances)
    elif mode == "table":
        base["data"] = _table_projection(instances)
    elif mode == "semantic":
        base["data"] = _semantic_projection(instances)
    elif mode == "lineage":
        base["data"] = _lineage_projection(instances)
    else:
        base["data"] = _graph_projection(mode, instances)
    base["instanceCount"] = len(instances)
    return base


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


def _table_projection(instances: list[dict]) -> dict:
    """AV-2：集成字典（编号/名称/层级/本体归属/生命周期/来源）。"""
    rows = [{
        "id": i["id"], "label": i["label"], "layer": i.get("layer"),
        "node": i.get("node_label") or "", "group": i.get("node_group") or "",
        "semanticRole": i.get("semantic_role"), "lifecycle": i.get("lifecycle_state"),
        "source": i.get("source_channel"), "confidence": i.get("confidence"),
    } for i in instances]
    return {"columns": ["id", "label", "layer", "node", "group", "semanticRole",
                        "lifecycle", "source", "confidence"], "rows": rows}


def _node_of(inst: dict) -> dict:
    group = inst.get("node_group") or inst.get("data_group") or ""
    layer = inst.get("layer") or "L1"
    return {
        "id": f"i{inst['id']}", "label": inst["label"], "group": group or "未分类",
        "layer": layer, "role": inst.get("semantic_role"), "kind": "instance",
    }


def _graph_projection(mode: str, instances: list[dict]) -> dict:
    """network/radial/chain/layer/step/org：节点 + 边（按 data_group 关系链组织）。"""
    nodes = [_node_of(i) for i in instances]
    links: list[dict] = []
    # 同源 data_group 顺序连接形成链/步；同组连到组中心形成 network
    by_group: dict[str, list[dict]] = {}
    for n in nodes:
        by_group.setdefault(n["group"], []).append(n)
    for group, members in by_group.items():
        if mode in ("radial", "org") and len(members) > 1:
            center = members[0]
            center["role"] = center.get("role") or "center"
            for m in members[1:]:
                links.append({"source": center["id"], "target": m["id"], "relation": "contains"})
        elif mode in ("chain", "step", "layer", "network"):
            for a, b in zip(members, members[1:]):
                rel = "next" if mode == "step" else ("flow" if mode == "layer" else "relates")
                links.append({"source": a["id"], "target": b["id"], "relation": rel})
    return {
        "nodes": nodes, "links": links, "layout": mode,
        "groups": [{"name": k, "count": len(v)} for k, v in by_group.items()],
    }


def _semantic_projection(instances: list[dict]) -> dict:
    """DIV-1：语义网（本体节点 + 实例挂载）。"""
    nodes, links = [], []
    for i in instances:
        onode = i.get("ontology_node_id")
        on_label = i.get("node_label") or f"本体#{onode}"
        oid = f"o{onode}"
        if not any(n["id"] == oid for n in nodes):
            nodes.append({"id": oid, "label": on_label, "group": i.get("node_group") or "本体",
                          "kind": "ontology", "layer": "L0"})
        nid = f"i{i['id']}"
        nodes.append({"id": nid, "label": i["label"], "group": i.get("node_group") or "实例",
                      "kind": "instance", "layer": i.get("layer")})
        links.append({"source": nid, "target": oid, "relation": "instance_of"})
    return {"nodes": nodes, "links": links, "layout": "semantic"}


def _lineage_projection(instances: list[dict]) -> dict:
    """DIV-2：谱系（按来源通道 × 版本分层）。"""
    stages: dict[str, list[dict]] = {}
    for i in instances:
        key = f"source:{i.get('source_channel') or 'unknown'}"
        stages.setdefault(key, []).append({
            "id": f"i{i['id']}", "label": i["label"],
            "lifecycle": i.get("lifecycle_state"),
        })
    links = []
    keys = list(stages)
    for a, b in zip(keys, keys[1:]):
        for src in stages[a]:
            for tgt in stages[b][:3]:
                links.append({"source": src["id"], "target": tgt["id"], "relation": "derived_from"})
    return {"stages": [{"name": k, "items": v} for k, v in stages.items()],
            "links": links, "layout": "lineage"}

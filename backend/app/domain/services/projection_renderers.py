"""视图投影纯渲染函数：输入数据、输出展示结构，不依赖数据库。

从 projection_service 抽离，便于单测与复用。函数名保留下划线前缀以兼容原调用点。
"""
from __future__ import annotations


def _apply_edits(data: dict, edits: dict) -> dict:
    """把人工修订层叠加到投影图上：坐标/标签覆盖、删除节点、新增节点与边。"""
    if "nodes" not in data:
        return data
    overrides = {e["nodeId"]: e for e in edits.get("nodes", []) if not e.get("deleted")}
    removed = {e["nodeId"] for e in edits.get("nodes", []) if e.get("deleted")}
    nodes: list[dict] = []
    existing: set[str] = set()
    for n in data.get("nodes", []):
        if n.get("id") in removed:
            continue
        existing.add(n.get("id"))
        ov = overrides.get(n.get("id"))
        if ov:
            n = dict(n)
            if ov.get("label"):
                n["label"] = ov["label"]
            if ov.get("group"):
                n["group"] = ov["group"]
            n["x"] = ov["x"]
            n["y"] = ov["y"]
        nodes.append(n)
    for nid, ov in overrides.items():
        if nid in existing:
            continue
        nodes.append({
            "id": nid, "label": ov.get("label") or nid,
            "group": ov.get("group") or "手工节点",
            "kind": ov.get("kind") or "manual",
            "x": ov["x"], "y": ov["y"], "manual": True,
        })
    links = [l for l in data.get("links", [])
             if l.get("source") not in removed and l.get("target") not in removed]
    for e in edits.get("edges", []):
        if e.get("deleted") or e["source"] in removed or e["target"] in removed:
            continue
        if any(l.get("source") == e["source"] and l.get("target") == e["target"]
               for l in links):
            continue
        links.append({"source": e["source"], "target": e["target"],
                      "relation": e.get("relation") or "manual", "manual": True})
    return {**data, "nodes": nodes, "links": links,
            "edited": bool(edits.get("nodes") or edits.get("edges"))}


def _instance_task_map(task_dim: dict | None) -> dict[int, list[str]]:
    """从任务维度构建 instance_id → task_codes 映射（投影内部辅助）。"""
    if not task_dim or not task_dim.get("tasks"):
        return {}
    out: dict[int, list[str]] = {}
    for t in task_dim["tasks"]:
        for iid in t.get("instanceIds", []):
            out.setdefault(int(iid), []).append(t["code"])
    return out


def _node_of(inst: dict) -> dict:
    group = inst.get("node_group") or inst.get("data_group") or ""
    layer = inst.get("layer") or "L1"
    return {
        "id": f"i{inst['id']}", "label": inst["label"], "group": group or "未分类",
        "layer": layer, "role": inst.get("semantic_role"), "kind": "instance",
    }


def _table_projection(instances: list[dict], task_dim: dict | None = None) -> dict:
    """AV-2：集成字典（编号/名称/层级/本体归属/生命周期/来源/任务域）。"""
    by_instance = _instance_task_map(task_dim)
    rows = [{
        "id": i["id"], "label": i["label"], "layer": i.get("layer"),
        "node": i.get("node_label") or "", "group": i.get("node_group") or "",
        "semanticRole": i.get("semantic_role"), "lifecycle": i.get("lifecycle_state"),
        "source": i.get("source_channel"), "confidence": i.get("confidence"),
        "taskCodes": by_instance.get(int(i["id"]), []),
    } for i in instances]
    return {"columns": ["id", "label", "layer", "node", "group", "semanticRole",
                        "lifecycle", "source", "confidence", "taskCodes"], "rows": rows}


def _graph_projection(mode: str, instances: list[dict], task_dim: dict | None = None) -> dict:
    """network/radial/chain/layer/step/org：节点 + 边（按 data_group 关系链组织）。"""
    nodes = [_node_of(i) for i in instances]
    links: list[dict] = []
    if task_dim:
        nodes.extend(task_dim.get("taskNodes", []))
        links.extend(task_dim.get("taskLinks", []))
        by_instance = _instance_task_map(task_dim)
        for n in list(nodes):
            if n.get("kind") == "instance":
                for code in by_instance.get(int(str(n["id"]).lstrip("i")), []):
                    links.append({"source": n["id"], "target": f"task:{code}",
                                  "relation": "instance_of_task"})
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


def _semantic_projection(instances: list[dict], task_dim: dict | None = None) -> dict:
    """DIV-1：语义网（基础本体节点 + 任务领域本体节点 + 实例挂载）。"""
    nodes, links = [], []
    if task_dim:
        nodes.extend(task_dim.get("taskNodes", []))
        links.extend(task_dim.get("taskLinks", []))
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
        for code in _instance_task_map(task_dim).get(int(i["id"]), []):
            links.append({"source": nid, "target": f"task:{code}", "relation": "instance_of_task"})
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

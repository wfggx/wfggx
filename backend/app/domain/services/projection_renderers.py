"""视图投影纯渲染函数：输入数据、输出展示结构，不依赖数据库。

从 projection_service 抽离，便于单测与复用。函数名保留下划线前缀以兼容原调用点。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力


def _apply_edits(data: dict, edits: dict) -> dict: # 调用 _apply_edits：执行对应业务步骤
    """把人工修订层叠加到投影图上：坐标/标签覆盖、删除节点、新增节点与边。"""
    if "nodes" not in data:  # 条件判定："nodes" not in data:，命中后进入对应处理分支
        return data # 返回当前计算或渲染结果
    overrides = {e["nodeId"]: e for e in edits.get("nodes", []) if not e.get("deleted")} # 调用 get：按键读取字段值
    removed = {e["nodeId"] for e in edits.get("nodes", []) if e.get("deleted")} # 调用 get：按键读取字段值
    nodes: list[dict] = [] # 接口入参 nodes，由调用方按契约传入
    existing: set[str] = set() # 接口入参 existing，由调用方按契约传入
    for n in data.get("nodes", []):  # 遍历处理：n in data.get("nodes", []):，逐项执行下方逻辑
        if n.get("id") in removed:  # 条件判定：n.get("id") in removed:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        existing.add(n.get("id")) # 调用 get：按键读取字段值
        ov = overrides.get(n.get("id")) # 调用 get：按键读取字段值
        if ov:  # 条件判定：ov:，命中后进入对应处理分支
            n = dict(n) # 调用 dict：执行对应业务步骤
            if ov.get("label"):  # 条件判定：中文字段标签映射，命中后进入对应处理分支
                n["label"] = ov["label"]  # 接收中文字段标签映射入参，供本步骤按该维度处理
            if ov.get("group"):  # 条件判定：ov.get("group"):，命中后进入对应处理分支
                n["group"] = ov["group"] # 传入 n["group"] 参数
            n["x"] = ov["x"] # 传入 n["x"] 参数
            n["y"] = ov["y"] # 传入 n["y"] 参数
        nodes.append(n) # 调用 append：追加条目到集合
    for nid, ov in overrides.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        if nid in existing:  # 条件判定：nid in existing:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        nodes.append({ # 调用 append：追加条目到集合
            "id": nid, "label": ov.get("label") or nid,  # 处理中文字段标签映射
            "group": ov.get("group") or "手工节点", # 映射 group → ov.get("group") or "手工节点，用于筛选与中文展示
            "kind": ov.get("kind") or "manual", # 映射 kind → ov.get("kind") or "manual，用于筛选与中文展示
            "x": ov["x"], "y": ov["y"], "manual": True, # 映射 x → ov["x"], "y": ov["y"], "manual": True，用于筛选与中文展示
        })
    links = [l for l in data.get("links", []) # 调用 get：按键读取字段值
             if l.get("source") not in removed and l.get("target") not in removed]  # 条件判定：l.get("source") not in removed and l.get("tar，命中后进入对应处理分支
    for e in edits.get("edges", []):  # 遍历处理：e in edits.get("edges", []):，逐项执行下方逻辑
        if e.get("deleted") or e["source"] in removed or e["target"] in removed:  # 条件判定：e.get("deleted") or e["source"] in removed or，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if any(l.get("source") == e["source"] and l.get("target") == e["target"]  # 条件判定：any(l.get("source") == e["source"] and l.get(，命中后进入对应处理分支
               for l in links):  # 遍历处理：l in links):，逐项执行下方逻辑
            continue # 按业务契约完成当前步骤处理
        links.append({"source": e["source"], "target": e["target"], # 调用 append：追加条目到集合
                      "relation": e.get("relation") or "manual", "manual": True})  # 执行调用：关系
    return {**data, "nodes": nodes, "links": links, # 返回当前计算或渲染结果
            "edited": bool(edits.get("nodes") or edits.get("edges"))} # 映射 edited → bool(edits.get("nodes") or edits.get("edges"))，用于筛选与中文展示


def _instance_task_map(task_dim: dict | None) -> dict[int, list[str]]: # 调用 _instance_task_map：执行对应业务步骤
    """从任务维度构建 instance_id → task_codes 映射（投影内部辅助）。"""
    if not task_dim or not task_dim.get("tasks"):  # 条件判定：not task_dim or not task_dim.get("tasks"):，命中后进入对应处理分支
        return {} # 返回当前计算或渲染结果
    out: dict[int, list[str]] = {} # 接口入参 out，由调用方按契约传入
    for t in task_dim["tasks"]:  # 遍历处理：t in task_dim["tasks"]:，逐项执行下方逻辑
        for iid in t.get("instanceIds", []):  # 遍历处理：iid in t.get("instanceIds", []):，逐项执行下方逻辑
            out.setdefault(int(iid), []).append(t["code"])  # 执行调用：编码
    return out # 返回当前计算或渲染结果


def _node_of(inst: dict) -> dict: # 调用 _node_of：执行对应业务步骤
    group = inst.get("node_group") or inst.get("data_group") or ""  # 设定 group：DM2 数据组
    layer = inst.get("layer") or "L1"  # 接收本体层级入参，供本步骤按该维度处理
    return { # 返回当前计算或渲染结果
        "id": f"i{inst['id']}", "label": inst["label"], "group": group or "未分类",  # 处理中文字段标签映射
        "layer": layer, "role": inst.get("semantic_role"), "kind": "instance",  # 处理语义角色码、知识实例、本体层级、角色
    }


def _table_projection(instances: list[dict], task_dim: dict | None = None) -> dict: # 调用 _table_projection：执行对应业务步骤
    """AV-2：集成字典（编号/名称/层级/本体归属/生命周期/来源/任务域）。"""
    by_instance = _instance_task_map(task_dim) # 调用 _instance_task_map：执行对应业务步骤
    rows = [{ # 设定 rows：保存当前步骤处理结果
        "id": i["id"], "label": i["label"], "layer": i.get("layer"),  # 处理本体层级、中文字段标签映射
        "node": i.get("node_label") or "", "group": i.get("node_group") or "",  # 处理节点
        "semanticRole": i.get("semantic_role"), "lifecycle": i.get("lifecycle_state"),  # 处理语义角色码
        "source": i.get("source_channel"), "confidence": i.get("confidence"),  # 处理抽取通道、置信度
        "taskCodes": by_instance.get(int(i["id"]), []), # 映射 taskCodes → by_instance.get(int(i["id"]), [])，用于筛选与中文展示
    } for i in instances] # 按业务契约完成当前步骤处理
    return {"columns": ["id", "label", "layer", "node", "group", "semanticRole",  # 返回本体层级、中文字段标签映射、节点，作为本步骤输出
                        "lifecycle", "source", "confidence", "taskCodes"], "rows": rows}  # 处理置信度


def _graph_projection(mode: str, instances: list[dict], task_dim: dict | None = None) -> dict: # 调用 _graph_projection：执行对应业务步骤
    """network/radial/chain/layer/step/org：节点 + 边（按 data_group 关系链组织）。"""
    nodes = [_node_of(i) for i in instances] # 调用 _node_of：执行对应业务步骤
    links: list[dict] = [] # 接口入参 links，由调用方按契约传入
    if task_dim:  # 条件判定：task_dim:，命中后进入对应处理分支
        nodes.extend(task_dim.get("taskNodes", [])) # 调用 get：按键读取字段值
        links.extend(task_dim.get("taskLinks", [])) # 调用 get：按键读取字段值
        by_instance = _instance_task_map(task_dim) # 调用 _instance_task_map：执行对应业务步骤
        for n in list(nodes):  # 遍历处理：n in list(nodes):，逐项执行下方逻辑
            if n.get("kind") == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
                for code in by_instance.get(int(str(n["id"]).lstrip("i")), []):  # 遍历处理：编码，逐项执行下方逻辑
                    links.append({"source": n["id"], "target": f"task:{code}",  # 处理编码、任务要素
                                  "relation": "instance_of_task"})  # 处理关系
    by_group: dict[str, list[dict]] = {} # 接口入参 by_group，由调用方按契约传入
    for n in nodes:  # 遍历处理：n in nodes:，逐项执行下方逻辑
        by_group.setdefault(n["group"], []).append(n) # 调用 append：追加条目到集合
    for group, members in by_group.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        if mode in ("radial", "org") and len(members) > 1:  # 条件判定：mode in ("radial", "org") and len(members) > ，命中后进入对应处理分支
            center = members[0] # 设定 center：保存当前步骤处理结果
            center["role"] = center.get("role") or "center"  # 接收角色入参，供本步骤按该维度处理
            for m in members[1:]:  # 遍历处理：m in members[1:]:，逐项执行下方逻辑
                links.append({"source": center["id"], "target": m["id"], "relation": "contains"})  # 执行调用：关系
        elif mode in ("chain", "step", "layer", "network"):  # 条件判定：本体层级，命中后进入对应处理分支
            for a, b in zip(members, members[1:]):  # 遍历处理：a, b in zip(members, members[1:]):，逐项执行下方逻辑
                rel = "next" if mode == "step" else ("flow" if mode == "layer" else "relates")  # 设定 rel：本体层级
                links.append({"source": a["id"], "target": b["id"], "relation": rel})  # 执行调用：关系
    return { # 返回当前计算或渲染结果
        "nodes": nodes, "links": links, "layout": mode, # 映射 nodes → nodes, "links": links, "layout": mode，用于筛选与中文展示
        "groups": [{"name": k, "count": len(v)} for k, v in by_group.items()],  # 处理数据条目、名称
    }


def _semantic_projection(instances: list[dict], task_dim: dict | None = None) -> dict: # 调用 _semantic_projection：执行对应业务步骤
    """DIV-1：语义网（基础本体节点 + 任务领域本体节点 + 实例挂载）。"""
    nodes, links = [], [] # 传入 nodes, links 参数
    if task_dim:  # 条件判定：task_dim:，命中后进入对应处理分支
        nodes.extend(task_dim.get("taskNodes", [])) # 调用 get：按键读取字段值
        links.extend(task_dim.get("taskLinks", [])) # 调用 get：按键读取字段值
    for i in instances:  # 遍历处理：i in instances:，逐项执行下方逻辑
        onode = i.get("ontology_node_id")  # 设定 onode：本体节点锚点
        on_label = i.get("node_label") or f"本体#{onode}" # 调用 get：按键读取字段值
        oid = f"o{onode}" # 设定 oid：保存当前步骤处理结果
        if not any(n["id"] == oid for n in nodes):  # 条件判定：not any(n["id"] == oid for n in nodes):，命中后进入对应处理分支
            nodes.append({"id": oid, "label": on_label, "group": i.get("node_group") or "本体",  # 处理中文字段标签映射
                          "kind": "ontology", "layer": "L0"})  # 处理本体层级
        nid = f"i{i['id']}" # 设定 nid：保存当前步骤处理结果
        nodes.append({"id": nid, "label": i["label"], "group": i.get("node_group") or "实例",  # 处理中文字段标签映射
                      "kind": "instance", "layer": i.get("layer")})  # 执行调用：知识实例、本体层级
        links.append({"source": nid, "target": oid, "relation": "instance_of"})  # 执行调用：关系
        for code in _instance_task_map(task_dim).get(int(i["id"]), []):  # 遍历处理：编码，逐项执行下方逻辑
            links.append({"source": nid, "target": f"task:{code}", "relation": "instance_of_task"})  # 执行调用：关系、编码、任务要素
    return {"nodes": nodes, "links": links, "layout": "semantic"} # 返回当前计算或渲染结果


def _lineage_projection(instances: list[dict]) -> dict: # 调用 _lineage_projection：执行对应业务步骤
    """DIV-2：谱系（按来源通道 × 版本分层）。"""
    stages: dict[str, list[dict]] = {} # 接口入参 stages，由调用方按契约传入
    for i in instances:  # 遍历处理：i in instances:，逐项执行下方逻辑
        key = f"source:{i.get('source_channel') or 'unknown'}"  # 设定 key：抽取通道
        stages.setdefault(key, []).append({ # 调用 append：追加条目到集合
            "id": f"i{i['id']}", "label": i["label"],  # 处理中文字段标签映射
            "lifecycle": i.get("lifecycle_state"), # 映射 lifecycle → i.get("lifecycle_state")，用于筛选与中文展示
        })
    links = [] # 设定 links：保存当前步骤处理结果
    keys = list(stages) # 调用 list：执行对应业务步骤
    for a, b in zip(keys, keys[1:]):  # 遍历处理：a, b in zip(keys, keys[1:]):，逐项执行下方逻辑
        for src in stages[a]:  # 遍历处理：src in stages[a]:，逐项执行下方逻辑
            for tgt in stages[b][:3]:  # 遍历处理：tgt in stages[b][:3]:，逐项执行下方逻辑
                links.append({"source": src["id"], "target": tgt["id"], "relation": "derived_from"})  # 执行调用：关系
    return {"stages": [{"name": k, "items": v} for k, v in stages.items()],  # 返回数据条目、名称，作为本步骤输出
            "links": links, "layout": "lineage"} # 映射 links → links, "layout": "lineage，用于筛选与中文展示

"""DoDAF 2.02 全部 52 视图的标准展示形式映射与演示数据。

依据 DoDAF 2.02 官方模型定义（dowcio.war.gov / linked.archi viewpoint 目录），
每张视图都有典型图形形式。DoDAF 2.0 采用 Fit-for-Purpose 原则：规范约束数据内容，
不强制唯一画法；但工程落地仍需要为每类视图选定一种清晰的主展示形式。

本模块提供：
1. PRESENTATION：52 视图 → 标准展示形式
2. PRESENTATION_LABEL：形式中文名
3. demo_data(code, presentation)：按形式生成条令领域演示数据，
   使矩阵/序列图/组织结构图/时序图/关联关系图等形式特征明显可见。
"""
from __future__ import annotations

import hashlib

# 52 视图 → 标准展示形式
# matrix矩阵 / sequence序列图 / org组织结构图 / timeline时序图 / network关联关系图
# tree分解树 / state状态机 / er实体关系 / flow活动流 / table表格 / stats统计
PRESENTATION: dict[str, str] = {
    "AV-1": "stats",
    "AV-2": "table",
    "CV-1": "network",
    "CV-2": "tree",
    "CV-3": "timeline",
    "CV-4": "network",
    "CV-5": "matrix",
    "CV-6": "matrix",
    "CV-7": "matrix",
    "DIV-1": "er",
    "DIV-2": "er",
    "DIV-3": "table",
    "OV-1": "network",
    "OV-2": "network",
    "OV-3": "matrix",
    "OV-4": "org",
    "OV-5a": "tree",
    "OV-5b": "flow",
    "OV-6a": "state",
    "OV-6b": "state",
    "OV-6c": "sequence",
    "PV-1": "org",
    "PV-2": "timeline",
    "PV-3": "matrix",
    "SvcV-1": "network",
    "SvcV-2": "network",
    "SvcV-3a": "matrix",
    "SvcV-3b": "matrix",
    "SvcV-4": "flow",
    "SvcV-5": "matrix",
    "SvcV-6": "matrix",
    "SvcV-7": "table",
    "SvcV-8": "timeline",
    "SvcV-9": "table",
    "SvcV-10a": "state",
    "SvcV-10b": "state",
    "SvcV-10c": "sequence",
    "StdV-1": "table",
    "StdV-2": "table",
    "SV-1": "network",
    "SV-2": "network",
    "SV-3": "matrix",
    "SV-4": "flow",
    "SV-5a": "matrix",
    "SV-5b": "matrix",
    "SV-6": "matrix",
    "SV-7": "table",
    "SV-8": "timeline",
    "SV-9": "table",
    "SV-10a": "state",
    "SV-10b": "state",
    "SV-10c": "sequence",
}

PRESENTATION_LABEL: dict[str, str] = {
    "stats": "统计概览", "table": "表格", "matrix": "矩阵",
    "sequence": "序列图", "org": "组织结构图", "timeline": "时序图",
    "network": "关联关系图", "tree": "分解树", "state": "状态机图",
    "er": "实体关系图", "flow": "活动流图",
}

# 依据官方 View type 归纳的形式说明，用于前端 tooltip
PRESENTATION_BASIS: dict[str, str] = {
    "matrix": "官方 View type: Matrix（如 OV-3/SV-3/CV-5/6/7 皆为矩阵）",
    "sequence": "官方命名为 Event-Trace，典型画法为序列图/时序图（OV-6c/SvcV-10c/SV-10c）",
    "org": "官方 View type: Diagram，组织角色关系画法（OV-4 Organizational Relationships Chart）",
    "timeline": "能力阶段/项目进度/系统演进，官方按时间点或时间段描述（CV-3/PV-2/SV-8）",
    "network": "官方 View type: Diagram，节点与互连画法（OV-1/OV-2/SV-1/SvcV-1）",
    "tree": "官方明确 hierarchical structure（CV-2 能力分类 / OV-5a 活动分解树）",
    "state": "官方基于 statechart diagram（OV-6b/SvcV-10b/SV-10b State Transition）",
    "er": "官方 View type: Diagram，数据实体及关系（DIV-1/DIV-2）",
    "flow": "活动及输入输出数据流（OV-5b/SvcV-4/SV-4）",
    "table": "官方 View type: Catalog/Table（AV-2 集成字典 / 度量矩阵）",
    "stats": "AV-1 概述与摘要信息，统计卡汇总",
}


def presentation_of(code: str) -> str:
    return PRESENTATION.get(code, "network")


def _seed(code: str) -> int:
    return int(hashlib.md5(code.encode("utf-8")).hexdigest()[:8], 16)


def _pick(code: str, pool: list[str], n: int) -> list[str]:
    s = _seed(code)
    out: list[str] = []
    for i in range(n):
        out.append(pool[(s // (7 ** i)) % len(pool)])
    # 去重后补足
    seen: set[str] = set()
    uniq = [x for x in out if not (x in seen or seen.add(x))]
    for x in pool:
        if len(uniq) >= n:
            break
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq[:n]


CAPS = ["指挥控制", "火力打击", "侦察情报", "通信保障", "后勤保障", "机动投送", "防护生存", "信息对抗"]
ORGS = ["战区司令部", "陆军集团军", "合成师", "装甲旅", "步兵营", "侦察连", "通信连", "后勤保障旅"]
ACTIVITIES = ["占领集结地域", "组织侦察", "建立通信", "火力准备", "机动突进", "正面攻击", "侧翼迂回", "巩固阵地"]
SYSTEMS = ["指挥信息系统", "野战通信网", "雷达侦察系统", "火力控制系统", "后勤管理平台", "北斗导航终端"]
SERVICES = ["情报融合服务", "指挥协同服务", "通信中继服务", "目标指示服务", "态势共享服务", "后勤查询服务"]
DATA_ENTITIES = ["作战部队", "目标对象", "作战任务", "空间位置", "时间窗口", "资源装备", "情报报告", "命令指令"]
STANDARDS = ["数据元格式规范", "战术通信协议", "接口交换标准", "情报描述规范", "时统同步标准", "安全保密规范"]


def _matrix(code: str) -> dict:
    rows = _pick(code + "r", CAPS, 5)
    cols = _pick(code + "c", ACTIVITIES, 5)
    vals = ["强支撑", "支撑", "一般", "弱", "—"]
    cells = []
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            v = vals[(i * 3 + j + _seed(code) % 3) % len(vals)]
            cells.append({"row": r, "col": c, "value": v,
                          "level": 0 if v == "强支撑" else 1 if v == "支撑" else 2 if v == "一般" else 3})
    return {"rows": rows, "cols": cols, "cells": cells,
            "rowLabel": "能力/系统", "colLabel": "活动/节点"}


def _sequence(code: str) -> dict:
    lanes = _pick(code + "l", ORGS[:6] + SYSTEMS[:4], 5)
    actions = _pick(code + "a", ["上报态势", "下达指令", "请求火力", "确认目标", "协同通报", "反馈结果", "转发情报", "建立链路"], 8)
    messages = []
    for i, act in enumerate(actions):
        frm = lanes[i % len(lanes)]
        to = lanes[(i + 1 + i % 2) % len(lanes)]
        if to == frm:
            to = lanes[(i + 2) % len(lanes)]
        messages.append({
            "id": f"m{i+1}", "from": frm, "to": to, "label": act,
            "order": i + 1, "time": f"T+{i * 2}min", "kind": "solid" if i % 3 else "dashed",
        })
    return {"lifelines": lanes, "messages": messages,
            "note": "事件追踪（Event-Trace）：按时间顺序排列的消息交换"}


def _org(code: str) -> dict:
    nodes = [
        {"id": "n1", "label": ORGS[0], "parent": None, "role": "最高指挥"},
        {"id": "n2", "label": ORGS[1], "parent": "n1", "role": "战役指挥"},
        {"id": "n3", "label": ORGS[2], "parent": "n1", "role": "战役指挥"},
        {"id": "n4", "label": ORGS[3], "parent": "n2", "role": "战术指挥"},
        {"id": "n5", "label": ORGS[4], "parent": "n2", "role": "战术指挥"},
        {"id": "n6", "label": ORGS[5], "parent": "n3", "role": "侦察分队"},
        {"id": "n7", "label": ORGS[6], "parent": "n3", "role": "通信分队"},
        {"id": "n8", "label": ORGS[7], "parent": "n1", "role": "保障分队"},
    ]
    links = [{"source": n["parent"], "target": n["id"], "relation": "commands"}
             for n in nodes if n["parent"]]
    return {"nodes": nodes, "links": links, "layout": "org"}


def _timeline(code: str) -> dict:
    lanes = _pick(code + "t", CAPS[:4], 4)
    phases = ["准备阶段", "展开阶段", "突击阶段", "巩固阶段"]
    items = []
    for li, lane in enumerate(lanes):
        for pi, ph in enumerate(phases):
            start = pi * 2 + (li % 2)
            items.append({"lane": lane, "label": f"{ph}·{lane}", "start": start,
                          "end": start + 2 + (pi % 2), "phase": ph})
    milestones = [
        {"at": 2, "label": "完成展开"}, {"at": 5, "label": "发起突击"},
        {"at": 8, "label": "达成目标"},
    ]
    return {"lanes": lanes, "items": items, "milestones": milestones,
            "scaleMax": 10, "note": "按时间段/时间点描述能力或项目的阶段性进展"}


def _network(code: str) -> dict:
    nodes = []
    groups = ["指挥节点", "侦察节点", "火力节点", "保障节点"]
    names = _pick(code + "n", ORGS + SYSTEMS, 10)
    for i, name in enumerate(names):
        nodes.append({"id": f"n{i+1}", "label": name, "group": groups[i % len(groups)],
                      "kind": "node", "role": groups[i % len(groups)]})
    links = []
    for i in range(len(nodes) - 1):
        links.append({"source": f"n{i+1}", "target": f"n{i+2}",
                      "relation": "resource_flow", "label": _pick(code + "e", ["情报", "指令", "火力", "保障"], 1)[0]})
    for i in range(0, len(nodes) - 2, 3):
        links.append({"source": f"n{i+1}", "target": f"n{i+3}", "relation": "needline", "label": "协同"})
    return {"nodes": nodes, "links": links, "layout": "network",
            "groups": [{"name": g, "count": sum(1 for n in nodes if n["group"] == g)} for g in groups]}


def _tree(code: str) -> dict:
    roots = _pick(code + "tr", CAPS, 3)
    nodes = [{"id": "root", "label": "顶层任务/能力", "parent": None, "level": 0, "kind": "root"}]
    idx = 1
    for r in roots:
        rid = f"n{idx}"; idx += 1
        nodes.append({"id": rid, "label": r, "parent": "root", "level": 1, "kind": "branch"})
        subs = _pick(code + r, ACTIVITIES, 2)
        for s in subs:
            nodes.append({"id": f"n{idx}", "label": s, "parent": rid, "level": 2, "kind": "leaf"})
            idx += 1
    links = [{"source": n["parent"], "target": n["id"], "relation": "decomposes"}
             for n in nodes if n["parent"]]
    return {"nodes": nodes, "links": links, "layout": "tree"}


def _state(code: str) -> dict:
    states = [
        {"id": "s1", "label": "待命", "initial": True},
        {"id": "s2", "label": "展开"},
        {"id": "s3", "label": "接敌"},
        {"id": "s4", "label": "攻击"},
        {"id": "s5", "label": "巩固"},
        {"id": "s6", "label": "撤回", "final": True},
    ]
    transitions = [
        {"from": "s1", "to": "s2", "event": "收到展开命令"},
        {"from": "s2", "to": "s3", "event": "发现敌情"},
        {"from": "s3", "to": "s4", "event": "攻击令下达"},
        {"from": "s4", "to": "s5", "event": "目标达成"},
        {"from": "s5", "to": "s1", "event": "重新部署"},
        {"from": "s3", "to": "s6", "event": "撤退命令"},
        {"from": "s4", "to": "s6", "event": "终止行动"},
    ]
    return {"states": states, "transitions": transitions,
            "note": "状态机（statechart）：状态随事件触发而转换"}


def _er(code: str) -> dict:
    entities = [
        {"id": "e1", "label": "作战部队", "attrs": [
            {"name": "部队编号", "type": "string", "pk": True},
            {"name": "名称", "type": "string"}, {"name": "级别", "type": "enum"}]},
        {"id": "e2", "label": "作战任务", "attrs": [
            {"name": "任务编号", "type": "string", "pk": True},
            {"name": "任务名称", "type": "string"}, {"name": "时限", "type": "datetime"}]},
        {"id": "e3", "label": "目标对象", "attrs": [
            {"name": "目标编号", "type": "string", "pk": True},
            {"name": "类型", "type": "enum"}, {"name": "位置", "type": "geo"}]},
        {"id": "e4", "label": "情报报告", "attrs": [
            {"name": "报告编号", "type": "string", "pk": True},
            {"name": "来源", "type": "string"}, {"name": "置信度", "type": "float"}]},
        {"id": "e5", "label": "资源装备", "attrs": [
            {"name": "装备编号", "type": "string", "pk": True},
            {"name": "类别", "type": "enum"}, {"name": "状态", "type": "enum"}]},
    ]
    relations = [
        {"from": "e1", "to": "e2", "label": "执行", "cardinality": "1:N"},
        {"from": "e2", "to": "e3", "label": "针对", "cardinality": "N:M"},
        {"from": "e3", "to": "e4", "label": "描述", "cardinality": "1:N"},
        {"from": "e1", "to": "e5", "label": "编配", "cardinality": "1:N"},
        {"from": "e4", "to": "e2", "label": "支撑", "cardinality": "N:1"},
    ]
    return {"entities": entities, "relations": relations, "layout": "er"}


def _flow(code: str) -> dict:
    acts = _pick(code + "f", ACTIVITIES, 8)
    nodes = [{"id": f"a{i+1}", "label": a, "kind": "activity", "group": "作战活动"}
             for i, a in enumerate(acts)]
    links = []
    for i in range(len(nodes) - 1):
        links.append({"source": f"a{i+1}", "target": f"a{i+2}",
                      "relation": "data_flow", "label": _pick(code + "d", ["情报", "指令", "火力", "态势"], 1)[0]})
    links.append({"source": "a8", "target": "a3", "relation": "feedback", "label": "反馈"})
    return {"nodes": nodes, "links": links, "layout": "flow"}


def _table(code: str) -> dict:
    pool = STANDARDS if code.startswith("StdV") else (DATA_ENTITIES if code.startswith("DIV") else CAPS)
    rows = [{"序号": i + 1, "名称": x, "类别": _pick(code + x, ["基础", "通用", "专用", "待确认"], 1)[0],
             "状态": "现行" if i % 3 else "计划", "说明": f"{x}相关定义与约束"}
            for i, x in enumerate(pool)]
    return {"columns": ["序号", "名称", "类别", "状态", "说明"], "rows": rows}


def _stats(code: str) -> dict:
    return {
        "cards": [
            {"label": "知识实例", "value": 228}, {"label": "本体关系边", "value": 486},
            {"label": "L1 领域节点", "value": 62}, {"label": "视图总数", "value": 52},
        ],
        "entityTypeDistribution": [{"name": c, "value": 10 + (i * 7) % 40}
                                   for i, c in enumerate(CAPS)],
        "layerDistribution": [{"name": "L1 领域", "value": 62}, {"name": "L2 任务", "value": 180},
                              {"name": "L3 实例", "value": 228}],
        "relationFrequency": [{"code": "supports", "count": 120}, {"code": "flows_to", "count": 98},
                              {"code": "commands", "count": 76}, {"code": "derived_from", "count": 54}],
        "semanticRoleCoverage": [{"role": "SR-01", "count": 88}, {"role": "SR-02", "count": 64},
                                 {"role": "SR-03", "count": 42}],
    }


_BUILDERS = {
    "matrix": _matrix, "sequence": _sequence, "org": _org, "timeline": _timeline,
    "network": _network, "tree": _tree, "state": _state, "er": _er,
    "flow": _flow, "table": _table, "stats": _stats,
}


def demo_data(code: str, presentation: str | None = None) -> dict:
    p = presentation or presentation_of(code)
    return _BUILDERS.get(p, _network)(code)


def all_demo() -> dict[str, dict]:
    return {code: demo_data(code) for code in PRESENTATION}

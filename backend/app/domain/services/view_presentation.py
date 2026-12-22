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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import hashlib  # 引入 hashlib：提供本模块所需的基础能力

# 52 视图 → 标准展示形式
# matrix矩阵 / sequence序列图 / org组织结构图 / timeline时序图 / network关联关系图
# tree分解树 / state状态机 / er实体关系 / flow活动流 / table表格 / stats统计
PRESENTATION: dict[str, str] = {
    "AV-1": "stats", # 映射 AV-1 → stats，用于筛选与中文展示
    "AV-2": "table", # 映射 AV-2 → table，用于筛选与中文展示
    "CV-1": "network", # 映射 CV-1 → network，用于筛选与中文展示
    "CV-2": "tree", # 映射 CV-2 → tree，用于筛选与中文展示
    "CV-3": "timeline", # 映射 CV-3 → timeline，用于筛选与中文展示
    "CV-4": "network", # 映射 CV-4 → network，用于筛选与中文展示
    "CV-5": "matrix",  # 处理矩阵
    "CV-6": "matrix",  # 处理矩阵
    "CV-7": "matrix",  # 处理矩阵
    "DIV-1": "er", # 映射 DIV-1 → er，用于筛选与中文展示
    "DIV-2": "er", # 映射 DIV-2 → er，用于筛选与中文展示
    "DIV-3": "table", # 映射 DIV-3 → table，用于筛选与中文展示
    "OV-1": "network", # 映射 OV-1 → network，用于筛选与中文展示
    "OV-2": "network", # 映射 OV-2 → network，用于筛选与中文展示
    "OV-3": "matrix",  # 处理矩阵
    "OV-4": "org", # 映射 OV-4 → org，用于筛选与中文展示
    "OV-5a": "tree", # 映射 OV-5a → tree，用于筛选与中文展示
    "OV-5b": "flow", # 映射 OV-5b → flow，用于筛选与中文展示
    "OV-6a": "state", # 映射 OV-6a → state，用于筛选与中文展示
    "OV-6b": "state", # 映射 OV-6b → state，用于筛选与中文展示
    "OV-6c": "sequence", # 映射 OV-6c → sequence，用于筛选与中文展示
    "PV-1": "org", # 映射 PV-1 → org，用于筛选与中文展示
    "PV-2": "timeline", # 映射 PV-2 → timeline，用于筛选与中文展示
    "PV-3": "matrix",  # 处理矩阵
    "SvcV-1": "network", # 映射 SvcV-1 → network，用于筛选与中文展示
    "SvcV-2": "network", # 映射 SvcV-2 → network，用于筛选与中文展示
    "SvcV-3a": "matrix",  # 处理矩阵
    "SvcV-3b": "matrix",  # 处理矩阵
    "SvcV-4": "flow", # 映射 SvcV-4 → flow，用于筛选与中文展示
    "SvcV-5": "matrix",  # 处理矩阵
    "SvcV-6": "matrix",  # 处理矩阵
    "SvcV-7": "table", # 映射 SvcV-7 → table，用于筛选与中文展示
    "SvcV-8": "timeline", # 映射 SvcV-8 → timeline，用于筛选与中文展示
    "SvcV-9": "table", # 映射 SvcV-9 → table，用于筛选与中文展示
    "SvcV-10a": "state", # 映射 SvcV-10a → state，用于筛选与中文展示
    "SvcV-10b": "state", # 映射 SvcV-10b → state，用于筛选与中文展示
    "SvcV-10c": "sequence", # 映射 SvcV-10c → sequence，用于筛选与中文展示
    "StdV-1": "table", # 映射 StdV-1 → table，用于筛选与中文展示
    "StdV-2": "table", # 映射 StdV-2 → table，用于筛选与中文展示
    "SV-1": "network", # 映射 SV-1 → network，用于筛选与中文展示
    "SV-2": "network", # 映射 SV-2 → network，用于筛选与中文展示
    "SV-3": "matrix",  # 处理矩阵
    "SV-4": "flow", # 映射 SV-4 → flow，用于筛选与中文展示
    "SV-5a": "matrix",  # 处理矩阵
    "SV-5b": "matrix",  # 处理矩阵
    "SV-6": "matrix",  # 处理矩阵
    "SV-7": "table", # 映射 SV-7 → table，用于筛选与中文展示
    "SV-8": "timeline", # 映射 SV-8 → timeline，用于筛选与中文展示
    "SV-9": "table", # 映射 SV-9 → table，用于筛选与中文展示
    "SV-10a": "state", # 映射 SV-10a → state，用于筛选与中文展示
    "SV-10b": "state", # 映射 SV-10b → state，用于筛选与中文展示
    "SV-10c": "sequence", # 映射 SV-10c → sequence，用于筛选与中文展示
}

PRESENTATION_LABEL: dict[str, str] = { # 接口入参 PRESENTATION_LABEL，由调用方按契约传入
    "stats": "统计概览", "table": "表格", "matrix": "矩阵",  # 处理矩阵
    "sequence": "序列图", "org": "组织结构图", "timeline": "时序图", # 映射 sequence → 序列图", "org": "组织结构图", "timeline": "时序图，用于筛选与中文展示
    "network": "关联关系图", "tree": "分解树", "state": "状态机图", # 映射 network → 关联关系图", "tree": "分解树", "state": "状态机图，用于筛选与中文展示
    "er": "实体关系图", "flow": "活动流图", # 映射 er → 实体关系图", "flow": "活动流图，用于筛选与中文展示
}

# 依据官方 View type 归纳的形式说明，用于前端 tooltip
PRESENTATION_BASIS: dict[str, str] = {
    "matrix": "官方 View type: Matrix（如 OV-3/SV-3/CV-5/6/7 皆为矩阵）",  # 处理矩阵
    "sequence": "官方命名为 Event-Trace，典型画法为序列图/时序图（OV-6c/SvcV-10c/SV-10c）", # 映射 sequence → 官方命名为 Event-Trace，典型画法为序列图/时序图（OV-6c/SvcV-10c/SV-10c），用于筛选与中文展示
    "org": "官方 View type: Diagram，组织角色关系画法（OV-4 Organizational Relationships Chart）", # 映射 org → 官方 View type: Diagram，组织角色关系画法（OV-4 Organizational Relationships Chart），用于筛选与中文展示
    "timeline": "能力阶段/项目进度/系统演进，官方按时间点或时间段描述（CV-3/PV-2/SV-8）", # 映射 timeline → 能力阶段/项目进度/系统演进，官方按时间点或时间段描述（CV-3/PV-2/SV-8），用于筛选与中文展示
    "network": "官方 View type: Diagram，节点与互连画法（OV-1/OV-2/SV-1/SvcV-1）", # 映射 network → 官方 View type: Diagram，节点与互连画法（OV-1/OV-2/SV-1/SvcV-1），用于筛选与中文展示
    "tree": "官方明确 hierarchical structure（CV-2 能力分类 / OV-5a 活动分解树）", # 映射 tree → 官方明确 hierarchical structure（CV-2 能力分类 / OV-5a 活动分解树），用于筛选与中文展示
    "state": "官方基于 statechart diagram（OV-6b/SvcV-10b/SV-10b State Transition）", # 映射 state → 官方基于 statechart diagram（OV-6b/SvcV-10b/SV-10b State Transition），用于筛选与中文展示
    "er": "官方 View type: Diagram，数据实体及关系（DIV-1/DIV-2）", # 映射 er → 官方 View type: Diagram，数据实体及关系（DIV-1/DIV-2），用于筛选与中文展示
    "flow": "活动及输入输出数据流（OV-5b/SvcV-4/SV-4）", # 映射 flow → 活动及输入输出数据流（OV-5b/SvcV-4/SV-4），用于筛选与中文展示
    "table": "官方 View type: Catalog/Table（AV-2 集成字典 / 度量矩阵）", # 映射 table → 官方 View type: Catalog/Table（AV-2 集成字典 / 度量矩阵），用于筛选与中文展示
    "stats": "AV-1 概述与摘要信息，统计卡汇总", # 映射 stats → AV-1 概述与摘要信息，统计卡汇总，用于筛选与中文展示
}


def presentation_of(code: str) -> str:  # 定义 presentation_of：编码
    return PRESENTATION.get(code, "network")  # 返回编码，作为本步骤输出


def _seed(code: str) -> int:  # 定义 _seed：编码
    return int(hashlib.md5(code.encode("utf-8")).hexdigest()[:8], 16)  # 返回编码，作为本步骤输出


def _pick(code: str, pool: list[str], n: int) -> list[str]:  # 定义 _pick：编码
    s = _seed(code)  # 设定 s：编码
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    for i in range(n):  # 遍历处理：i in range(n):，逐项执行下方逻辑
        out.append(pool[(s // (7 ** i)) % len(pool)]) # 调用 len：获取集合长度
    # 去重后补足
    seen: set[str] = set()
    uniq = [x for x in out if not (x in seen or seen.add(x))] # 调用 add：执行对应业务步骤
    for x in pool:  # 遍历处理：x in pool:，逐项执行下方逻辑
        if len(uniq) >= n:  # 条件判定：len(uniq) >= n:，命中后进入对应处理分支
            break  # 处理break
        if x not in seen:  # 条件判定：x not in seen:，命中后进入对应处理分支
            seen.add(x) # 调用 add：执行对应业务步骤
            uniq.append(x) # 调用 append：追加条目到集合
    return uniq[:n] # 返回当前计算或渲染结果


CAPS = ["指挥控制", "火力打击", "侦察情报", "通信保障", "后勤保障", "机动投送", "防护生存", "信息对抗"] # 定义模块级常量 CAPS，约束处理边界
ORGS = ["战区司令部", "陆军集团军", "合成师", "装甲旅", "步兵营", "侦察连", "通信连", "后勤保障旅"] # 定义模块级常量 ORGS，约束处理边界
ACTIVITIES = ["占领集结地域", "组织侦察", "建立通信", "火力准备", "机动突进", "正面攻击", "侧翼迂回", "巩固阵地"] # 定义模块级常量 ACTIVITIES，约束处理边界
SYSTEMS = ["指挥信息系统", "野战通信网", "雷达侦察系统", "火力控制系统", "后勤管理平台", "北斗导航终端"] # 定义模块级常量 SYSTEMS，约束处理边界
SERVICES = ["情报融合服务", "指挥协同服务", "通信中继服务", "目标指示服务", "态势共享服务", "后勤查询服务"] # 定义模块级常量 SERVICES，约束处理边界
DATA_ENTITIES = ["作战部队", "目标对象", "作战任务", "空间位置", "时间窗口", "资源装备", "情报报告", "命令指令"] # 定义模块级常量 DATA_ENTITIES，约束处理边界
STANDARDS = ["数据元格式规范", "战术通信协议", "接口交换标准", "情报描述规范", "时统同步标准", "安全保密规范"] # 定义模块级常量 STANDARDS，约束处理边界


def _matrix(code: str) -> dict:  # 定义 _matrix：编码
    rows = _pick(code + "r", CAPS, 5)  # 设定 rows：编码
    cols = _pick(code + "c", ACTIVITIES, 5)  # 设定 cols：编码
    vals = ["强支撑", "支撑", "一般", "弱", "—"] # 设定 vals：保存当前步骤处理结果
    cells = [] # 设定 cells：保存当前步骤处理结果
    for i, r in enumerate(rows):  # 遍历处理：i, r in enumerate(rows):，逐项执行下方逻辑
        for j, c in enumerate(cols):  # 遍历处理：j, c in enumerate(cols):，逐项执行下方逻辑
            v = vals[(i * 3 + j + _seed(code) % 3) % len(vals)]  # 设定 v：编码
            cells.append({"row": r, "col": c, "value": v, # 调用 append：追加条目到集合
                          "level": 0 if v == "强支撑" else 1 if v == "支撑" else 2 if v == "一般" else 3}) # 映射 level → 0 if v == "强支撑" else 1 if v == "支撑" else 2 if v == "一般" else 3})，用于筛选与中文展示
    return {"rows": rows, "cols": cols, "cells": cells, # 返回当前计算或渲染结果
            "rowLabel": "能力/系统", "colLabel": "活动/节点"} # 映射 rowLabel → 能力/系统", "colLabel": "活动/节点，用于筛选与中文展示


def _sequence(code: str) -> dict:  # 定义 _sequence：编码
    lanes = _pick(code + "l", ORGS[:6] + SYSTEMS[:4], 5)  # 设定 lanes：编码
    actions = _pick(code + "a", ["上报态势", "下达指令", "请求火力", "确认目标", "协同通报", "反馈结果", "转发情报", "建立链路"], 8)  # 设定 actions：编码
    messages = [] # 设定 messages：保存当前步骤处理结果
    for i, act in enumerate(actions):  # 遍历处理：i, act in enumerate(actions):，逐项执行下方逻辑
        frm = lanes[i % len(lanes)] # 调用 len：获取集合长度
        to = lanes[(i + 1 + i % 2) % len(lanes)] # 调用 len：获取集合长度
        if to == frm:  # 条件判定：to == frm:，命中后进入对应处理分支
            to = lanes[(i + 2) % len(lanes)] # 调用 len：获取集合长度
        messages.append({ # 调用 append：追加条目到集合
            "id": f"m{i+1}", "from": frm, "to": to, "label": act,  # 处理中文字段标签映射
            "order": i + 1, "time": f"T+{i * 2}min", "kind": "solid" if i % 3 else "dashed",  # 处理排序
        })
    return {"lifelines": lanes, "messages": messages, # 返回当前计算或渲染结果
            "note": "事件追踪（Event-Trace）：按时间顺序排列的消息交换"} # 映射 note → 事件追踪（Event-Trace）：按时间顺序排列的消息交换，用于筛选与中文展示


def _org(code: str) -> dict:  # 定义 _org：编码
    nodes = [ # 设定 nodes：保存当前步骤处理结果
        {"id": "n1", "label": ORGS[0], "parent": None, "role": "最高指挥"},  # 处理中文字段标签映射、角色
        {"id": "n2", "label": ORGS[1], "parent": "n1", "role": "战役指挥"},  # 处理中文字段标签映射、角色
        {"id": "n3", "label": ORGS[2], "parent": "n1", "role": "战役指挥"},  # 处理中文字段标签映射、角色
        {"id": "n4", "label": ORGS[3], "parent": "n2", "role": "战术指挥"},  # 处理中文字段标签映射、角色
        {"id": "n5", "label": ORGS[4], "parent": "n2", "role": "战术指挥"},  # 处理中文字段标签映射、角色
        {"id": "n6", "label": ORGS[5], "parent": "n3", "role": "侦察分队"},  # 处理中文字段标签映射、角色
        {"id": "n7", "label": ORGS[6], "parent": "n3", "role": "通信分队"},  # 处理中文字段标签映射、角色
        {"id": "n8", "label": ORGS[7], "parent": "n1", "role": "保障分队"},  # 处理中文字段标签映射、角色
    ]
    links = [{"source": n["parent"], "target": n["id"], "relation": "commands"}  # 设定 links：关系
             for n in nodes if n["parent"]]  # 遍历处理：n in nodes if n["parent"]]，逐项执行下方逻辑
    return {"nodes": nodes, "links": links, "layout": "org"} # 返回当前计算或渲染结果


def _timeline(code: str) -> dict:  # 定义 _timeline：编码
    lanes = _pick(code + "t", CAPS[:4], 4)  # 设定 lanes：编码
    phases = ["准备阶段", "展开阶段", "突击阶段", "巩固阶段"] # 设定 phases：保存当前步骤处理结果
    items = []  # 设定 数据条目：数据条目
    for li, lane in enumerate(lanes):  # 遍历处理：li, lane in enumerate(lanes):，逐项执行下方逻辑
        for pi, ph in enumerate(phases):  # 遍历处理：pi, ph in enumerate(phases):，逐项执行下方逻辑
            start = pi * 2 + (li % 2) # 设定 start：保存当前步骤处理结果
            items.append({"lane": lane, "label": f"{ph}·{lane}", "start": start,  # 处理数据条目、中文字段标签映射
                          "end": start + 2 + (pi % 2), "phase": ph}) # 映射 end → start + 2 + (pi % 2), "phase": ph})，用于筛选与中文展示
    milestones = [ # 设定 milestones：保存当前步骤处理结果
        {"at": 2, "label": "完成展开"}, {"at": 5, "label": "发起突击"},  # 处理中文字段标签映射
        {"at": 8, "label": "达成目标"},  # 处理中文字段标签映射
    ]
    return {"lanes": lanes, "items": items, "milestones": milestones,  # 返回数据条目，作为本步骤输出
            "scaleMax": 10, "note": "按时间段/时间点描述能力或项目的阶段性进展"} # 映射 scaleMax → 10, "note": "按时间段/时间点描述能力或项目的阶段性进展，用于筛选与中文展示


def _network(code: str) -> dict:  # 定义 _network：编码
    nodes = [] # 设定 nodes：保存当前步骤处理结果
    groups = ["指挥节点", "侦察节点", "火力节点", "保障节点"] # 设定 groups：保存当前步骤处理结果
    names = _pick(code + "n", ORGS + SYSTEMS, 10)  # 设定 names：编码
    for i, name in enumerate(names):  # 遍历处理：名称，逐项执行下方逻辑
        nodes.append({"id": f"n{i+1}", "label": name, "group": groups[i % len(groups)],  # 处理中文字段标签映射、名称
                      "kind": "node", "role": groups[i % len(groups)]})  # 执行调用：节点、角色
    links = [] # 设定 links：保存当前步骤处理结果
    for i in range(len(nodes) - 1):  # 遍历处理：i in range(len(nodes) - 1):，逐项执行下方逻辑
        links.append({"source": f"n{i+1}", "target": f"n{i+2}", # 调用 append：追加条目到集合
                      "relation": "resource_flow", "label": _pick(code + "e", ["情报", "指令", "火力", "保障"], 1)[0]})  # 执行调用：资源流、关系、中文字段标签映射、编码
    for i in range(0, len(nodes) - 2, 3):  # 遍历处理：i in range(0, len(nodes) - 2, 3):，逐项执行下方逻辑
        links.append({"source": f"n{i+1}", "target": f"n{i+3}", "relation": "needline", "label": "协同"})  # 执行调用：关系、中文字段标签映射
    return {"nodes": nodes, "links": links, "layout": "network", # 返回当前计算或渲染结果
            "groups": [{"name": g, "count": sum(1 for n in nodes if n["group"] == g)} for g in groups]}  # 设定 名称：名称


def _tree(code: str) -> dict:  # 定义 _tree：编码
    roots = _pick(code + "tr", CAPS, 3)  # 设定 roots：编码
    nodes = [{"id": "root", "label": "顶层任务/能力", "parent": None, "level": 0, "kind": "root"}]  # 设定 nodes：中文字段标签映射
    idx = 1  # 设定 idx：idx = 1
    for r in roots:  # 遍历处理：r in roots:，逐项执行下方逻辑
        rid = f"n{idx}"; idx += 1 # 设定 rid：保存当前步骤处理结果
        nodes.append({"id": rid, "label": r, "parent": "root", "level": 1, "kind": "branch"})  # 执行调用：中文字段标签映射
        subs = _pick(code + r, ACTIVITIES, 2)  # 设定 subs：编码
        for s in subs:  # 遍历处理：s in subs:，逐项执行下方逻辑
            nodes.append({"id": f"n{idx}", "label": s, "parent": rid, "level": 2, "kind": "leaf"})  # 执行调用：中文字段标签映射
            idx += 1 # 传入 idx + 参数
    links = [{"source": n["parent"], "target": n["id"], "relation": "decomposes"}  # 设定 links：关系
             for n in nodes if n["parent"]]  # 遍历处理：n in nodes if n["parent"]]，逐项执行下方逻辑
    return {"nodes": nodes, "links": links, "layout": "tree"} # 返回当前计算或渲染结果


def _state(code: str) -> dict:  # 定义 _state：编码
    states = [ # 设定 states：保存当前步骤处理结果
        {"id": "s1", "label": "待命", "initial": True},  # 处理中文字段标签映射
        {"id": "s2", "label": "展开"},  # 处理中文字段标签映射
        {"id": "s3", "label": "接敌"},  # 处理中文字段标签映射
        {"id": "s4", "label": "攻击"},  # 处理中文字段标签映射
        {"id": "s5", "label": "巩固"},  # 处理中文字段标签映射
        {"id": "s6", "label": "撤回", "final": True},  # 处理中文字段标签映射
    ]
    transitions = [ # 设定 transitions：保存当前步骤处理结果
        {"from": "s1", "to": "s2", "event": "收到展开命令"}, # 按业务契约完成当前步骤处理
        {"from": "s2", "to": "s3", "event": "发现敌情"}, # 按业务契约完成当前步骤处理
        {"from": "s3", "to": "s4", "event": "攻击令下达"}, # 按业务契约完成当前步骤处理
        {"from": "s4", "to": "s5", "event": "目标达成"}, # 按业务契约完成当前步骤处理
        {"from": "s5", "to": "s1", "event": "重新部署"}, # 按业务契约完成当前步骤处理
        {"from": "s3", "to": "s6", "event": "撤退命令"}, # 按业务契约完成当前步骤处理
        {"from": "s4", "to": "s6", "event": "终止行动"}, # 按业务契约完成当前步骤处理
    ]
    return {"states": states, "transitions": transitions, # 返回当前计算或渲染结果
            "note": "状态机（statechart）：状态随事件触发而转换"} # 映射 note → 状态机（statechart）：状态随事件触发而转换，用于筛选与中文展示


def _er(code: str) -> dict:  # 定义 _er：编码
    entities = [ # 设定 entities：保存当前步骤处理结果
        {"id": "e1", "label": "作战部队", "attrs": [  # 处理中文字段标签映射
            {"name": "部队编号", "type": "string", "pk": True},  # 处理名称
            {"name": "名称", "type": "string"}, {"name": "级别", "type": "enum"}]},  # 处理名称
        {"id": "e2", "label": "作战任务", "attrs": [  # 处理中文字段标签映射
            {"name": "任务编号", "type": "string", "pk": True},  # 处理名称
            {"name": "任务名称", "type": "string"}, {"name": "时限", "type": "datetime"}]},  # 处理名称
        {"id": "e3", "label": "目标对象", "attrs": [  # 处理中文字段标签映射
            {"name": "目标编号", "type": "string", "pk": True},  # 处理名称
            {"name": "类型", "type": "enum"}, {"name": "位置", "type": "geo"}]},  # 处理名称
        {"id": "e4", "label": "情报报告", "attrs": [  # 处理中文字段标签映射
            {"name": "报告编号", "type": "string", "pk": True},  # 处理名称
            {"name": "来源", "type": "string"}, {"name": "置信度", "type": "float"}]},  # 处理名称
        {"id": "e5", "label": "资源装备", "attrs": [  # 处理中文字段标签映射
            {"name": "装备编号", "type": "string", "pk": True},  # 处理名称
            {"name": "类别", "type": "enum"}, {"name": "状态", "type": "enum"}]},  # 处理名称
    ]
    relations = [ # 设定 relations：保存当前步骤处理结果
        {"from": "e1", "to": "e2", "label": "执行", "cardinality": "1:N"},  # 处理中文字段标签映射
        {"from": "e2", "to": "e3", "label": "针对", "cardinality": "N:M"},  # 处理中文字段标签映射
        {"from": "e3", "to": "e4", "label": "描述", "cardinality": "1:N"},  # 处理中文字段标签映射
        {"from": "e1", "to": "e5", "label": "编配", "cardinality": "1:N"},  # 处理中文字段标签映射
        {"from": "e4", "to": "e2", "label": "支撑", "cardinality": "N:1"},  # 处理中文字段标签映射
    ]
    return {"entities": entities, "relations": relations, "layout": "er"} # 返回当前计算或渲染结果


def _flow(code: str) -> dict:  # 定义 _flow：编码
    acts = _pick(code + "f", ACTIVITIES, 8)  # 设定 acts：编码
    nodes = [{"id": f"a{i+1}", "label": a, "kind": "activity", "group": "作战活动"}  # 设定 nodes：活动、中文字段标签映射
             for i, a in enumerate(acts)]  # 遍历处理：i, a in enumerate(acts)]，逐项执行下方逻辑
    links = [] # 设定 links：保存当前步骤处理结果
    for i in range(len(nodes) - 1):  # 遍历处理：i in range(len(nodes) - 1):，逐项执行下方逻辑
        links.append({"source": f"a{i+1}", "target": f"a{i+2}", # 调用 append：追加条目到集合
                      "relation": "data_flow", "label": _pick(code + "d", ["情报", "指令", "火力", "态势"], 1)[0]})  # 执行调用：关系、中文字段标签映射、编码
    links.append({"source": "a8", "target": "a3", "relation": "feedback", "label": "反馈"})  # 执行调用：关系、中文字段标签映射
    return {"nodes": nodes, "links": links, "layout": "flow"} # 返回当前计算或渲染结果


def _table(code: str) -> dict:  # 定义 _table：编码
    pool = STANDARDS if code.startswith("StdV") else (DATA_ENTITIES if code.startswith("DIV") else CAPS)  # 设定 pool：编码
    rows = [{"序号": i + 1, "名称": x, "类别": _pick(code + x, ["基础", "通用", "专用", "待确认"], 1)[0],  # 设定 rows：编码
             "状态": "现行" if i % 3 else "计划", "说明": f"{x}相关定义与约束"} # 映射 状态 → 现行" if i % 3 else "计划", "说明": f"{x}相关定义与约束，用于筛选与中文展示
            for i, x in enumerate(pool)]  # 遍历处理：i, x in enumerate(pool)]，逐项执行下方逻辑
    return {"columns": ["序号", "名称", "类别", "状态", "说明"], "rows": rows} # 返回当前计算或渲染结果


def _stats(code: str) -> dict:  # 定义 _stats：编码
    return { # 返回当前计算或渲染结果
        "cards": [ # 映射 cards → [，用于筛选与中文展示
            {"label": "知识实例", "value": 228}, {"label": "本体关系边", "value": 486},  # 处理中文字段标签映射
            {"label": "L1 领域节点", "value": 62}, {"label": "视图总数", "value": 52},  # 处理中文字段标签映射
        ],
        "entityTypeDistribution": [{"name": c, "value": 10 + (i * 7) % 40}  # 处理名称
                                   for i, c in enumerate(CAPS)],  # 遍历处理：i, c in enumerate(CAPS)],，逐项执行下方逻辑
        "layerDistribution": [{"name": "L1 领域", "value": 62}, {"name": "L2 任务", "value": 180},  # 处理名称
                              {"name": "L3 实例", "value": 228}],  # 处理名称
        "relationFrequency": [{"code": "supports", "count": 120}, {"code": "flows_to", "count": 98},  # 处理编码
                              {"code": "commands", "count": 76}, {"code": "derived_from", "count": 54}],  # 处理编码
        "semanticRoleCoverage": [{"role": "SR-01", "count": 88}, {"role": "SR-02", "count": 64},  # 处理角色
                                 {"role": "SR-03", "count": 42}],  # 处理角色
    }


_BUILDERS = { # 定义模块级常量 _BUILDERS，约束处理边界
    "matrix": _matrix, "sequence": _sequence, "org": _org, "timeline": _timeline,  # 处理矩阵
    "network": _network, "tree": _tree, "state": _state, "er": _er, # 映射 network → _network, "tree": _tree, "state": _state, "er": _er，用于筛选与中文展示
    "flow": _flow, "table": _table, "stats": _stats, # 映射 flow → _flow, "table": _table, "stats": _stats，用于筛选与中文展示
}


def demo_data(code: str, presentation: str | None = None) -> dict:  # 定义 demo_data：编码
    p = presentation or presentation_of(code)  # 设定 p：编码
    return _BUILDERS.get(p, _network)(code)  # 返回编码，作为本步骤输出


def all_demo() -> dict[str, dict]: # 调用 all_demo：执行对应业务步骤
    return {code: demo_data(code) for code in PRESENTATION}  # 返回编码，作为本步骤输出

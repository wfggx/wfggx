"""视图 / 语义网人工编辑的「实例数据校核」闸门。

所有视图节点/关系人工编辑在写入知识库（view_node_edit / view_edge_edit）之前，
必须先通过本闸门：校验编辑数据的结构合法性、端点存在性、关系自环/重复，
并对引用真实知识库对象（实例 / 本体节点 / 任务 / 术语）的节点做存在性校核。

设计原则：
- 视图与语义网共用同一套规则，编号 V1~V11，与抽取契约 C1~C9 区分；
  V8~V11 在传入 view_code 时启用，覆盖完整性/一致性/绑定/跨版本。
- 演示节点（a1/e1/s1/lane:/cell:/msg:/item:/mile: 等）与手工新增节点
  （manual:...）不强制在知识库存在，但要满足结构合法性。
- 引用真实对象的节点（i<N>/i:<N>/o:<N>/t:<N>/task:<CODE>）必须在知识库存在且未被
  逻辑删除，否则拒绝入库——这是「实例数据校核验证」的核心。
- 任何 error 级违规 → 抛 ContractViolationError(42200)，前端 toast 展示 violations。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import ContractViolationError, Violation  # 引入 app.core.errors：提供本模块所需的基础能力
from app.infrastructure.repositories import view_binding_repo as bindings  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

# 节点 ID → 知识库真实对象引用规则
_INST_VIEW_RE = re.compile(r"^i(\d+)$")            # 视图投影实例节点 i123
_INST_GRAPH_RE = re.compile(r"^i:(\d+)$")          # 语义网实例节点 i:123
_ONTO_RE = re.compile(r"^o:(\d+)$")                # 语义网本体节点 o:123
_TERM_RE = re.compile(r"^t:(\d+)$")                # 语义网术语节点 t:123
_TASK_RE = re.compile(r"^task:(.+)$")              # 任务节点 task:ART-1
# 演示/装饰性前缀：不要求知识库存在
_DEMO_PREFIXES = (
    "manual:", "cell:", "row:", "col:", "lane:", "msg:", "item:", "mile:", # 按业务契约完成当前步骤处理
    "s:", "e:", "a", "d", "task:",  # task: 交给 _TASK_RE 精确处理
)

# V9 关系端点类型白名单（无向对）：实例/本体/术语/任务之间的合法组合
_ALLOWED_EDGE_PAIRS = {
    frozenset(("instance", "instance")), frozenset(("instance", "ontology")),  # 处理知识实例
    frozenset(("instance", "term")), frozenset(("instance", "task")),  # 处理知识实例、运行术语库、任务要素
    frozenset(("ontology", "ontology")), frozenset(("ontology", "term")),  # 处理运行术语库
    frozenset(("ontology", "task")), frozenset(("term", "term")),  # 处理运行术语库、任务要素
    frozenset(("task", "task")),  # 处理任务要素
}


@dataclass # 按业务契约完成当前步骤处理
class EditValidationResult:  # 定义类 EditValidationResult：承载领域数据结构与行为
    conforms: bool = True  # 设定 七要素合规校验：七要素合规校验
    violations: list[Violation] = field(default_factory=list)  # 设定 校核违规项：校核违规项

    def add(self, rule: str, message: str, target: str | None = None,  # 定义 add：规则通道
            severity: str = "error") -> None: # 接口入参 severity，由调用方按契约传入
        self.violations.append(Violation(rule=rule, severity=severity,  # 设定 校核违规项、规则通道：规则通道
                                         target_id=target, message_zh=message))  # 设定 关系终点：关系终点

    def finalize(self) -> None: # 调用 finalize：执行对应业务步骤
        self.conforms = not any(v.severity == "error" for v in self.violations)  # 设定 七要素合规校验：校核违规项


def _active_ids(db: Session, table: str, ids: set[int], id_col: str = "id") -> set[int]: # 调用 _active_ids：执行对应业务步骤
    """查询给定 id 集合中真实存在（且未被逻辑删除）的记录 id。"""
    if not ids:  # 条件判定：not ids:，命中后进入对应处理分支
        return set() # 调用 set：设定字段值
    marks = ",".join(f":v{i}" for i, _ in enumerate(ids)) # 调用 enumerate：带序号遍历集合
    params = {f"v{i}": v for i, v in enumerate(ids)}  # 设定 请求参数：请求参数
    # 部分表带 deleted / is_deleted 字段，逐个探测列存在性
    cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()}
    where = f"{id_col} IN ({marks})" # 调用 IN：执行对应业务步骤
    if "deleted" in cols:  # 条件判定："deleted" in cols:，命中后进入对应处理分支
        where += " AND COALESCE(deleted,0)=0" # 调用 COALESCE：执行对应业务步骤
    elif "is_deleted" in cols:  # 条件判定：f "is_deleted" in cols:，命中后进入对应处理分支
        where += " AND COALESCE(is_deleted,0)=0" # 调用 COALESCE：执行对应业务步骤
    rows = db.execute(text(f"SELECT {id_col} FROM {table} WHERE {where}"), params).all()  # 设定 rows：请求参数
    return {int(r[0]) for r in rows} # 调用 int：转换为整数


def _ref_kind(node_id: str): # 调用 _ref_kind：执行对应业务步骤
    """识别节点 ID 引用的知识库对象类型，返回 (kind, raw) 或 None。"""
    for pattern, kind in ((_INST_VIEW_RE, "instance"), (_INST_GRAPH_RE, "instance"),  # 遍历处理：知识实例，逐项执行下方逻辑
                          (_ONTO_RE, "ontology"), (_TERM_RE, "term")):  # 处理运行术语库
        m = pattern.match(node_id) # 调用 match：执行对应业务步骤
        if m:  # 条件判定：m:，命中后进入对应处理分支
            return kind, m.group(1) # 调用 group：执行对应业务步骤
    m = _TASK_RE.match(node_id) # 调用 match：执行对应业务步骤
    if m:  # 条件判定：m:，命中后进入对应处理分支
        return "task", m.group(1)  # 返回任务要素，作为本步骤输出
    return None # 返回当前计算或渲染结果


def validate_edits(db: Session, nodes: list[dict], edges: list[dict], # 调用 validate_edits：执行对应业务步骤
                   view_code: str | None = None) -> EditValidationResult:  # 设定 DoDAF 视图码：DoDAF 视图码
    """校核一批编辑（节点 + 关系）。返回结构化结果；不抛异常。

    view_code 不为空时启用 V8~V11（完整性/一致性/绑定/跨版本），
    为空时仅做 V1~V7 结构校核（兼容纯单元测试调用）。
    """
    res = EditValidationResult() # 调用 EditValidationResult：执行对应业务步骤
    nodes = nodes or [] # 设定 nodes：保存当前步骤处理结果
    edges = edges or [] # 设定 edges：保存当前步骤处理结果

    # V1 节点格式：nodeId 非空、坐标有限、size/color 合法
    seen: set[str] = set()
    for n in nodes:  # 遍历处理：n in nodes:，逐项执行下方逻辑
        nid = str(n.get("nodeId") or "").strip() # 调用 strip：执行对应业务步骤
        if not nid:  # 条件判定：not nid:，命中后进入对应处理分支
            res.add("V1", "节点 ID 不能为空", None) # 调用 add：执行对应业务步骤
            continue # 按业务契约完成当前步骤处理
        if nid in seen:  # 条件判定：nid in seen:，命中后进入对应处理分支
            res.add("V1", "节点 ID 重复", nid) # 调用 add：执行对应业务步骤
            continue # 按业务契约完成当前步骤处理
        seen.add(nid) # 调用 add：执行对应业务步骤
        for axis in ("x", "y"):  # 遍历处理：axis in ("x", "y"):，逐项执行下方逻辑
            v = n.get(axis) # 调用 get：按键读取字段值
            if v is None or not isinstance(v, (int, float)) or v != v or abs(v) > 1e7:  # 条件判定：v is None or not isinstance(v, (int, float)) ，命中后进入对应处理分支
                res.add("V1", f"节点坐标 {axis} 非法", nid) # 调用 add：执行对应业务步骤
        sz = n.get("size") # 调用 get：按键读取字段值
        if sz is not None and (not isinstance(sz, (int, float)) or sz <= 0 or sz > 500):  # 条件判定：sz is not None and (not isinstance(sz, (int, ，命中后进入对应处理分支
            res.add("V1", "节点尺寸须在 (0,500]", nid) # 调用 add：执行对应业务步骤
        if n.get("deleted") and not (n.get("label") or "").strip():  # 条件判定：中文字段标签映射，命中后进入对应处理分支
            # 删除节点允许无 label，跳过
            pass

    # V2 关系格式：端点非空、非自环、无重复
    live_ids = {str(n.get("nodeId")) for n in nodes if not n.get("deleted")}
    edge_seen: set[tuple[str, str, str]] = set() # 接口入参 edge_seen，由调用方按契约传入
    for e in edges:  # 遍历处理：e in edges:，逐项执行下方逻辑
        s, t = str(e.get("source") or "").strip(), str(e.get("target") or "").strip() # 调用 strip：执行对应业务步骤
        rel = str(e.get("relation") or "manual")  # 设定 rel：关系
        if not s or not t:  # 条件判定：not s or not t:，命中后进入对应处理分支
            res.add("V2", "关系端点不能为空", None) # 调用 add：执行对应业务步骤
            continue # 按业务契约完成当前步骤处理
        if s == t:  # 条件判定：s == t:，命中后进入对应处理分支
            res.add("V2", "关系不能自环", s) # 调用 add：执行对应业务步骤
            continue # 按业务契约完成当前步骤处理
        key = (s, t, rel) # 设定 key：保存当前步骤处理结果
        if key in edge_seen:  # 条件判定：key in edge_seen:，命中后进入对应处理分支
            res.add("V2", "关系重复", f"{s}->{t}") # 调用 add：执行对应业务步骤
            continue # 按业务契约完成当前步骤处理
        edge_seen.add(key) # 调用 add：执行对应业务步骤

    # V3 端点存在性：未被删除的关系，其端点必须在本批节点集合（含被删节点也不允许指向已删）
    for e in edges:
        if e.get("deleted"):  # 条件判定：e.get("deleted"):，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        s, t = str(e.get("source") or ""), str(e.get("target") or "") # 调用 get：按键读取字段值
        for end in (s, t):  # 遍历处理：end in (s, t):，逐项执行下方逻辑
            if end not in seen:  # 条件判定：end not in seen:，命中后进入对应处理分支
                res.add("V3", f"关系端点节点不存在于编辑集: {end}", end) # 调用 add：执行对应业务步骤

    # V4 删除节点不得仍被未删除关系引用
    deleted_ids = {str(n.get("nodeId")) for n in nodes if n.get("deleted")}
    for e in edges:  # 遍历处理：e in edges:，逐项执行下方逻辑
        if e.get("deleted"):  # 条件判定：e.get("deleted"):，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        s, t = str(e.get("source") or ""), str(e.get("target") or "") # 调用 get：按键读取字段值
        if s in deleted_ids or t in deleted_ids:  # 条件判定：s in deleted_ids or t in deleted_ids:，命中后进入对应处理分支
            res.add("V4", "已删除节点仍被关系引用", s if s in deleted_ids else t) # 调用 add：执行对应业务步骤

    # V5 实例数据校核：引用真实知识库对象的节点必须存在
    refs: dict[str, list[tuple[str, str]]] = {"instance": [], "ontology": [], "term": [], "task": []}
    for nid in live_ids:  # 遍历处理：nid in live_ids:，逐项执行下方逻辑
        ref = _ref_kind(nid) # 调用 _ref_kind：执行对应业务步骤
        if ref:  # 条件判定：ref:，命中后进入对应处理分支
            refs[ref[0]].append((nid, ref[1])) # 调用 append：追加条目到集合

    try:  # 进入异常保护块，捕获下游依赖或数据异常
        inst_ids = _active_ids(db, "instance", {int(v) for _, v in refs["instance"]})  # 设定 inst_ids：知识实例
        onto_ids = _active_ids(db, "ontology_node", {int(v) for _, v in refs["ontology"]})  # 设定 onto_ids：本体节点表
        term_ids = _active_ids(db, "term", {int(v) for _, v in refs["term"]})  # 设定 term_ids：运行术语库
        task_codes = set() # 调用 set：设定字段值
        if refs["task"]:  # 条件判定：任务要素，命中后进入对应处理分支
            marks = ",".join(f":t{i}" for i, (_, v) in enumerate(refs["task"]))  # 设定 marks：任务要素
            params = {f"t{i}": v for i, (_, v) in enumerate(refs["task"])}  # 设定 请求参数：任务要素
            task_codes = {str(r[0]) for r in db.execute( # 调用 execute：执行数据库语句
                text(f"SELECT task_code FROM domain_ontology_task WHERE task_code IN ({marks})"),  # 处理ART 任务码
                params).all()}  # 处理请求参数
    except Exception as exc:  # 表缺失等环境问题 → 降级为 warning，不阻断编辑
        res.add("V5", f"实例数据校核查询异常，已降级: {exc}", None, severity="warning") # 调用 add：执行对应业务步骤
        inst_ids = onto_ids = term_ids = task_codes = set()  # type: ignore[assignment]

    for nid, raw in refs["instance"]:  # 遍历处理：知识实例，逐项执行下方逻辑
        if int(raw) not in inst_ids:  # 条件判定：int(raw) not in inst_ids:，命中后进入对应处理分支
            res.add("V5", f"引用的实例不存在或已删除（instance#{raw}）", nid)  # 执行调用：知识实例
    for nid, raw in refs["ontology"]:  # 遍历处理：nid, raw in refs["ontology"]:，逐项执行下方逻辑
        if int(raw) not in onto_ids:  # 条件判定：int(raw) not in onto_ids:，命中后进入对应处理分支
            res.add("V5", f"引用的本体节点不存在（ontology_node#{raw}）", nid)  # 执行调用：本体节点表
    for nid, raw in refs["term"]:  # 遍历处理：运行术语库，逐项执行下方逻辑
        if int(raw) not in term_ids:  # 条件判定：int(raw) not in term_ids:，命中后进入对应处理分支
            res.add("V5", f"引用的术语不存在（term#{raw}）", nid)  # 执行调用：运行术语库
    for nid, raw in refs["task"]:  # 遍历处理：任务要素，逐项执行下方逻辑
        if raw not in task_codes:  # 条件判定：raw not in task_codes:，命中后进入对应处理分支
            res.add("V5", f"引用的任务不存在（{raw}）", nid) # 调用 add：执行对应业务步骤

    # V6 手工新增节点必须有名称（避免空节点入库）
    for n in nodes:
        nid = str(n.get("nodeId") or "") # 调用 get：按键读取字段值
        if n.get("deleted"):  # 条件判定：n.get("deleted"):，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if nid.startswith("manual:") and not (n.get("label") or "").strip():  # 条件判定：中文字段标签映射，命中后进入对应处理分支
            res.add("V6", "手工新增节点缺少名称", nid) # 调用 add：执行对应业务步骤

    # V7 规模守卫：单次编辑量异常（防止误操作/脚本灌入）
    if len(nodes) > 5000 or len(edges) > 20000:
        res.add("V7", "单次编辑节点/关系数量超出安全上限", None) # 调用 add：执行对应业务步骤

    # ------------------------------------------------------------------
    # V8~V11：实例数据本体的完整性 / 一致性 / 绑定 / 跨版本校核
    # 仅在明确给出 view_code 时启用（真实编辑保存链路必定传入）
    # ------------------------------------------------------------------
    if view_code:
        node_map = {str(n.get("nodeId") or ""): n for n in nodes if n.get("nodeId")} # 调用 get：按键读取字段值

        def resolved_of(nid: str) -> dict | None: # 调用 resolved_of：执行对应业务步骤
            intrinsic = bindings.parse_intrinsic(nid) # 调用 parse_intrinsic：执行对应业务步骤
            if intrinsic:  # 条件判定：intrinsic:，命中后进入对应处理分支
                return {"objectType": intrinsic[0], "objectId": intrinsic[1], # 返回当前计算或渲染结果
                        "source": "intrinsic"} # 映射 source → intrinsic，用于筛选与中文展示
            if nid.startswith("task:"):  # 条件判定：任务要素，命中后进入对应处理分支
                return {"objectType": "task", "objectId": nid[5:], "source": "intrinsic"}  # 返回任务要素，作为本步骤输出
            return bound.get(nid) # 调用 get：按键读取字段值

        id_list = [nid for nid in live_ids # 设定 id_list：保存当前步骤处理结果
                   if nid not in {f"task:{raw}" for _, raw in refs["task"]}]  # 条件判定：任务要素，命中后进入对应处理分支
        bound = bindings.resolve_many(db, view_code, id_list)  # 设定 bound：DoDAF 视图码
        instance_meta: dict[str, dict] = {} # 接口入参 instance_meta，由调用方按契约传入

        # V10 绑定完整性：所有非内建节点必须绑定真实实例/本体/术语
        for nid in live_ids:
            if nid.startswith("task:"):  # 条件判定：任务要素，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            if not resolved_of(nid):  # 条件判定：not resolved_of(nid):，命中后进入对应处理分支
                res.add("V10", "节点未绑定实例/本体/术语，不能作为实例数据保存", nid) # 调用 add：执行对应业务步骤

        # V8 完整性：主名必填；实例需有本体归属，英文名/定义/证据缺失为警告
        for nid in live_ids:
            r = resolved_of(nid) # 调用 resolved_of：执行对应业务步骤
            if not r:  # 条件判定：not r:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            n = node_map.get(nid, {}) # 调用 get：按键读取字段值
            label = str(n.get("label") or "").strip()  # 接收中文字段标签映射入参，供本步骤按该维度处理
            label_en = str(n.get("labelEn") or "").strip()  # 接收英文标签入参，供本步骤按该维度处理
            definition = str(n.get("definition") or "").strip()  # 接收权威定义入参，供本步骤按该维度处理
            if not label:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
                res.add("V8", "实例数据节点缺少中文主名", nid) # 调用 add：执行对应业务步骤
            if r["objectType"] == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
                if not label_en:  # 条件判定：英文标签，命中后进入对应处理分支
                    res.add("V8", "实例数据节点缺少英文名", nid, severity="warning") # 调用 add：执行对应业务步骤
                if not definition:  # 条件判定：权威定义，命中后进入对应处理分支
                    res.add("V8", "实例数据节点缺少定义/说明", nid, severity="warning") # 调用 add：执行对应业务步骤
                try:  # 进入异常保护块，捕获下游依赖或数据异常
                    row = db.execute(text( # 调用 text：执行对应业务步骤
                        "SELECT ontology_node_id FROM instance WHERE id=:i"  # 设定 本体节点锚点、知识实例：本体节点锚点、知识实例
                    ), {"i": r["objectId"]}).mappings().first() # 调用 first：执行对应业务步骤
                    if not row or not row["ontology_node_id"]:  # 条件判定：本体节点锚点，命中后进入对应处理分支
                        res.add("V8", "实例缺少本体节点归属", nid) # 调用 add：执行对应业务步骤
                    else:  # 兜底分支：上述条件均未命中时执行
                        instance_meta[nid] = {"ontologyNodeId": row["ontology_node_id"], # 传入或设定 对应字段：本体节点锚点
                                              "label": label, "labelEn": label_en,  # 处理英文标签、中文字段标签映射
                                              "definition": definition}  # 处理权威定义
                    ev = db.execute(text( # 调用 text：执行对应业务步骤
                        "SELECT COUNT(*) FROM instance_evidence WHERE instance_id=:i" # 调用 COUNT：执行对应业务步骤
                    ), {"i": r["objectId"]}).scalar_one() # 调用 scalar_one：执行对应业务步骤
                    if ev == 0:  # 条件判定：ev == 0:，命中后进入对应处理分支
                        res.add("V8", "实例缺少证据锚点", nid, severity="warning") # 调用 add：执行对应业务步骤
                except Exception as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                    res.add("V8", f"实例完整性查询异常，已降级: {exc}", nid, # 调用 add：执行对应业务步骤
                            severity="warning") # 设定 severity：保存当前步骤处理结果

        # V9 一致性：同名不同对象、同名不同本体、关系端点类型白名单
        label_objects: dict[str, int] = {}
        for nid in live_ids:  # 遍历处理：nid in live_ids:，逐项执行下方逻辑
            r = resolved_of(nid) # 调用 resolved_of：执行对应业务步骤
            if not r or r["objectType"] != "instance":  # 条件判定：知识实例，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            label = str(node_map.get(nid, {}).get("label") or "").strip()  # 接收中文字段标签映射入参，供本步骤按该维度处理
            if not label:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            if label in label_objects and label_objects[label] != r["objectId"]:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
                res.add("V9", f"同一主名「{label}」绑定到不同实例，存在一致性冲突", nid)  # 执行调用：中文字段标签映射
            label_objects[label] = int(r["objectId"])  # 设定 中文字段标签映射：中文字段标签映射
            meta = instance_meta.get(nid) # 调用 get：按键读取字段值
            if not meta:  # 条件判定：not meta:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            others = db.execute(text( # 调用 text：执行对应业务步骤
                "SELECT id, ontology_node_id FROM instance WHERE label=:l AND id<>:i"  # 设定 本体节点锚点、知识实例：本体节点锚点、知识实例
            ), {"l": label, "i": r["objectId"]}).mappings().all()  # 执行调用：中文字段标签映射
            for other in others:  # 遍历处理：other in others:，逐项执行下方逻辑
                if other["ontology_node_id"] != meta["ontologyNodeId"]:  # 条件判定：本体节点锚点，命中后进入对应处理分支
                    res.add("V9", f"主名「{label}」在知识库中归属不同本体节点", nid,  # 处理中文字段标签映射
                            severity="warning") # 设定 severity：保存当前步骤处理结果
                    break  # 处理break
        for e in edges:  # 遍历处理：e in edges:，逐项执行下方逻辑
            if e.get("deleted"):  # 条件判定：e.get("deleted"):，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            s, t = str(e.get("source") or ""), str(e.get("target") or "") # 调用 get：按键读取字段值
            rs, rt = resolved_of(s), resolved_of(t) # 调用 resolved_of：执行对应业务步骤
            if not rs or not rt:  # 条件判定：not rs or not rt:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            if frozenset((rs["objectType"], rt["objectType"])) not in _ALLOWED_EDGE_PAIRS:  # 条件判定：frozenset((rs["objectType"], rt["objectType"]，命中后进入对应处理分支
                res.add("V9", f"关系端点类型不被允许: {rs['objectType']}→{rt['objectType']}", # 调用 add：执行对应业务步骤
                        f"{s}->{t}", severity="warning") # 传入或设定 对应字段：按业务契约赋值

        # V11 跨版本一致性：同 doc_no+revision 下同名实例的英文名/定义/密级应一致
        for nid in live_ids:
            r = resolved_of(nid) # 调用 resolved_of：执行对应业务步骤
            if not r or r["objectType"] != "instance":  # 条件判定：知识实例，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            meta = instance_meta.get(nid) # 调用 get：按键读取字段值
            if not meta or not meta["label"]:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            try:  # 进入异常保护块，捕获下游依赖或数据异常
                cur = db.execute(text( # 调用 text：执行对应业务步骤
                    "SELECT dv.id AS version_id, d.doc_no, d.revision_no "  # 处理版本号、版本归属
                    "FROM instance i LEFT JOIN document_version dv ON dv.id=i.version_id "  # 设定 文档版本表、知识实例：版本归属
                    "LEFT JOIN document d ON d.id=dv.document_id WHERE i.id=:i"  # 设定 浏览器文档对象：文档归属
                ), {"i": r["objectId"]}).mappings().first() # 调用 first：执行对应业务步骤
                if not cur or not cur["version_id"]:  # 条件判定：版本归属，命中后进入对应处理分支
                    continue # 按业务契约完成当前步骤处理
                # revision_no 可能为 NULL，SQL 中 = NULL 永不成立；用 IS 兼容空版本
                others = db.execute(text(
                    "SELECT i.id, i.label_en, i.definition, i.classification "  # 处理密级、权威定义、英文标签
                    "FROM instance i JOIN document_version dv ON dv.id=i.version_id "  # 设定 文档版本表、知识实例：版本归属
                    "JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
                    "WHERE d.doc_no IS :dn AND d.revision_no IS :rn AND i.label=:l AND i.id<>:i"  # 设定 版本号、中文字段标签映射：版本号、中文字段标签映射
                ), {"dn": cur["doc_no"], "rn": cur["revision_no"],  # 处理版本号
                    "l": meta["label"], "i": r["objectId"]}).mappings().all()  # 执行调用：中文字段标签映射
                for other in others:  # 遍历处理：other in others:，逐项执行下方逻辑
                    if (str(other["label_en"] or "").strip() != meta["labelEn"]  # 条件判定：英文标签，命中后进入对应处理分支
                            or str(other["definition"] or "").strip() != meta["definition"]):  # 接收权威定义入参，供本步骤按该维度处理
                        res.add("V11", f"同版本同名实例的属性不一致（instance#{other['id']}）",  # 处理知识实例
                                nid, severity="warning") # 传入 nid, severity 参数
                        break  # 处理break
            except Exception as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                res.add("V11", f"跨版本一致性查询异常，已降级: {exc}", nid, # 调用 add：执行对应业务步骤
                        severity="warning") # 设定 severity：保存当前步骤处理结果

    res.finalize() # 调用 finalize：执行对应业务步骤
    return res # 返回当前计算或渲染结果


def validate_or_raise(db: Session, nodes: list[dict], edges: list[dict], # 调用 validate_or_raise：执行对应业务步骤
                      view_code: str | None = None) -> EditValidationResult:  # 设定 DoDAF 视图码：DoDAF 视图码
    """校核并在存在 error 时抛 42200。"""
    res = validate_edits(db, nodes, edges, view_code)  # 设定 res：DoDAF 视图码
    if not res.conforms:  # 条件判定：七要素合规校验，命中后进入对应处理分支
        raise ContractViolationError(  # 抛出异常：ContractViolationError(，中止当前流程并向上层传播
            f"实例数据校核未通过（{len(res.violations)} 项）", violations=res.violations)  # 接收校核违规项入参，供本步骤按该维度处理
    return res # 返回当前计算或渲染结果

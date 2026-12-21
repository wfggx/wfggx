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
from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import ContractViolationError, Violation
from app.infrastructure.repositories import view_binding_repo as bindings

# 节点 ID → 知识库真实对象引用规则
_INST_VIEW_RE = re.compile(r"^i(\d+)$")            # 视图投影实例节点 i123
_INST_GRAPH_RE = re.compile(r"^i:(\d+)$")          # 语义网实例节点 i:123
_ONTO_RE = re.compile(r"^o:(\d+)$")                # 语义网本体节点 o:123
_TERM_RE = re.compile(r"^t:(\d+)$")                # 语义网术语节点 t:123
_TASK_RE = re.compile(r"^task:(.+)$")              # 任务节点 task:ART-1
# 演示/装饰性前缀：不要求知识库存在
_DEMO_PREFIXES = (
    "manual:", "cell:", "row:", "col:", "lane:", "msg:", "item:", "mile:",
    "s:", "e:", "a", "d", "task:",  # task: 交给 _TASK_RE 精确处理
)

# V9 关系端点类型白名单（无向对）：实例/本体/术语/任务之间的合法组合
_ALLOWED_EDGE_PAIRS = {
    frozenset(("instance", "instance")), frozenset(("instance", "ontology")),
    frozenset(("instance", "term")), frozenset(("instance", "task")),
    frozenset(("ontology", "ontology")), frozenset(("ontology", "term")),
    frozenset(("ontology", "task")), frozenset(("term", "term")),
    frozenset(("task", "task")),
}


@dataclass
class EditValidationResult:
    conforms: bool = True
    violations: list[Violation] = field(default_factory=list)

    def add(self, rule: str, message: str, target: str | None = None,
            severity: str = "error") -> None:
        self.violations.append(Violation(rule=rule, severity=severity,
                                         target_id=target, message_zh=message))

    def finalize(self) -> None:
        self.conforms = not any(v.severity == "error" for v in self.violations)


def _active_ids(db: Session, table: str, ids: set[int], id_col: str = "id") -> set[int]:
    """查询给定 id 集合中真实存在（且未被逻辑删除）的记录 id。"""
    if not ids:
        return set()
    marks = ",".join(f":v{i}" for i, _ in enumerate(ids))
    params = {f"v{i}": v for i, v in enumerate(ids)}
    # 部分表带 deleted / is_deleted 字段，逐个探测列存在性
    cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()}
    where = f"{id_col} IN ({marks})"
    if "deleted" in cols:
        where += " AND COALESCE(deleted,0)=0"
    elif "is_deleted" in cols:
        where += " AND COALESCE(is_deleted,0)=0"
    rows = db.execute(text(f"SELECT {id_col} FROM {table} WHERE {where}"), params).all()
    return {int(r[0]) for r in rows}


def _ref_kind(node_id: str):
    """识别节点 ID 引用的知识库对象类型，返回 (kind, raw) 或 None。"""
    for pattern, kind in ((_INST_VIEW_RE, "instance"), (_INST_GRAPH_RE, "instance"),
                          (_ONTO_RE, "ontology"), (_TERM_RE, "term")):
        m = pattern.match(node_id)
        if m:
            return kind, m.group(1)
    m = _TASK_RE.match(node_id)
    if m:
        return "task", m.group(1)
    return None


def validate_edits(db: Session, nodes: list[dict], edges: list[dict],
                   view_code: str | None = None) -> EditValidationResult:
    """校核一批编辑（节点 + 关系）。返回结构化结果；不抛异常。

    view_code 不为空时启用 V8~V11（完整性/一致性/绑定/跨版本），
    为空时仅做 V1~V7 结构校核（兼容纯单元测试调用）。
    """
    res = EditValidationResult()
    nodes = nodes or []
    edges = edges or []

    # V1 节点格式：nodeId 非空、坐标有限、size/color 合法
    seen: set[str] = set()
    for n in nodes:
        nid = str(n.get("nodeId") or "").strip()
        if not nid:
            res.add("V1", "节点 ID 不能为空", None)
            continue
        if nid in seen:
            res.add("V1", "节点 ID 重复", nid)
            continue
        seen.add(nid)
        for axis in ("x", "y"):
            v = n.get(axis)
            if v is None or not isinstance(v, (int, float)) or v != v or abs(v) > 1e7:
                res.add("V1", f"节点坐标 {axis} 非法", nid)
        sz = n.get("size")
        if sz is not None and (not isinstance(sz, (int, float)) or sz <= 0 or sz > 500):
            res.add("V1", "节点尺寸须在 (0,500]", nid)
        if n.get("deleted") and not (n.get("label") or "").strip():
            # 删除节点允许无 label，跳过
            pass

    # V2 关系格式：端点非空、非自环、无重复
    live_ids = {str(n.get("nodeId")) for n in nodes if not n.get("deleted")}
    edge_seen: set[tuple[str, str, str]] = set()
    for e in edges:
        s, t = str(e.get("source") or "").strip(), str(e.get("target") or "").strip()
        rel = str(e.get("relation") or "manual")
        if not s or not t:
            res.add("V2", "关系端点不能为空", None)
            continue
        if s == t:
            res.add("V2", "关系不能自环", s)
            continue
        key = (s, t, rel)
        if key in edge_seen:
            res.add("V2", "关系重复", f"{s}->{t}")
            continue
        edge_seen.add(key)

    # V3 端点存在性：未被删除的关系，其端点必须在本批节点集合（含被删节点也不允许指向已删）
    for e in edges:
        if e.get("deleted"):
            continue
        s, t = str(e.get("source") or ""), str(e.get("target") or "")
        for end in (s, t):
            if end not in seen:
                res.add("V3", f"关系端点节点不存在于编辑集: {end}", end)

    # V4 删除节点不得仍被未删除关系引用
    deleted_ids = {str(n.get("nodeId")) for n in nodes if n.get("deleted")}
    for e in edges:
        if e.get("deleted"):
            continue
        s, t = str(e.get("source") or ""), str(e.get("target") or "")
        if s in deleted_ids or t in deleted_ids:
            res.add("V4", "已删除节点仍被关系引用", s if s in deleted_ids else t)

    # V5 实例数据校核：引用真实知识库对象的节点必须存在
    refs: dict[str, list[tuple[str, str]]] = {"instance": [], "ontology": [], "term": [], "task": []}
    for nid in live_ids:
        ref = _ref_kind(nid)
        if ref:
            refs[ref[0]].append((nid, ref[1]))

    try:
        inst_ids = _active_ids(db, "instance", {int(v) for _, v in refs["instance"]})
        onto_ids = _active_ids(db, "ontology_node", {int(v) for _, v in refs["ontology"]})
        term_ids = _active_ids(db, "term", {int(v) for _, v in refs["term"]})
        task_codes = set()
        if refs["task"]:
            marks = ",".join(f":t{i}" for i, (_, v) in enumerate(refs["task"]))
            params = {f"t{i}": v for i, (_, v) in enumerate(refs["task"])}
            task_codes = {str(r[0]) for r in db.execute(
                text(f"SELECT task_code FROM domain_ontology_task WHERE task_code IN ({marks})"),
                params).all()}
    except Exception as exc:  # 表缺失等环境问题 → 降级为 warning，不阻断编辑
        res.add("V5", f"实例数据校核查询异常，已降级: {exc}", None, severity="warning")
        inst_ids = onto_ids = term_ids = task_codes = set()  # type: ignore[assignment]

    for nid, raw in refs["instance"]:
        if int(raw) not in inst_ids:
            res.add("V5", f"引用的实例不存在或已删除（instance#{raw}）", nid)
    for nid, raw in refs["ontology"]:
        if int(raw) not in onto_ids:
            res.add("V5", f"引用的本体节点不存在（ontology_node#{raw}）", nid)
    for nid, raw in refs["term"]:
        if int(raw) not in term_ids:
            res.add("V5", f"引用的术语不存在（term#{raw}）", nid)
    for nid, raw in refs["task"]:
        if raw not in task_codes:
            res.add("V5", f"引用的任务不存在（{raw}）", nid)

    # V6 手工新增节点必须有名称（避免空节点入库）
    for n in nodes:
        nid = str(n.get("nodeId") or "")
        if n.get("deleted"):
            continue
        if nid.startswith("manual:") and not (n.get("label") or "").strip():
            res.add("V6", "手工新增节点缺少名称", nid)

    # V7 规模守卫：单次编辑量异常（防止误操作/脚本灌入）
    if len(nodes) > 5000 or len(edges) > 20000:
        res.add("V7", "单次编辑节点/关系数量超出安全上限", None)

    # ------------------------------------------------------------------
    # V8~V11：实例数据本体的完整性 / 一致性 / 绑定 / 跨版本校核
    # 仅在明确给出 view_code 时启用（真实编辑保存链路必定传入）
    # ------------------------------------------------------------------
    if view_code:
        node_map = {str(n.get("nodeId") or ""): n for n in nodes if n.get("nodeId")}

        def resolved_of(nid: str) -> dict | None:
            intrinsic = bindings.parse_intrinsic(nid)
            if intrinsic:
                return {"objectType": intrinsic[0], "objectId": intrinsic[1],
                        "source": "intrinsic"}
            if nid.startswith("task:"):
                return {"objectType": "task", "objectId": nid[5:], "source": "intrinsic"}
            return bound.get(nid)

        id_list = [nid for nid in live_ids
                   if nid not in {f"task:{raw}" for _, raw in refs["task"]}]
        bound = bindings.resolve_many(db, view_code, id_list)
        instance_meta: dict[str, dict] = {}

        # V10 绑定完整性：所有非内建节点必须绑定真实实例/本体/术语
        for nid in live_ids:
            if nid.startswith("task:"):
                continue
            if not resolved_of(nid):
                res.add("V10", "节点未绑定实例/本体/术语，不能作为实例数据保存", nid)

        # V8 完整性：主名必填；实例需有本体归属，英文名/定义/证据缺失为警告
        for nid in live_ids:
            r = resolved_of(nid)
            if not r:
                continue
            n = node_map.get(nid, {})
            label = str(n.get("label") or "").strip()
            label_en = str(n.get("labelEn") or "").strip()
            definition = str(n.get("definition") or "").strip()
            if not label:
                res.add("V8", "实例数据节点缺少中文主名", nid)
            if r["objectType"] == "instance":
                if not label_en:
                    res.add("V8", "实例数据节点缺少英文名", nid, severity="warning")
                if not definition:
                    res.add("V8", "实例数据节点缺少定义/说明", nid, severity="warning")
                try:
                    row = db.execute(text(
                        "SELECT ontology_node_id FROM instance WHERE id=:i"
                    ), {"i": r["objectId"]}).mappings().first()
                    if not row or not row["ontology_node_id"]:
                        res.add("V8", "实例缺少本体节点归属", nid)
                    else:
                        instance_meta[nid] = {"ontologyNodeId": row["ontology_node_id"],
                                              "label": label, "labelEn": label_en,
                                              "definition": definition}
                    ev = db.execute(text(
                        "SELECT COUNT(*) FROM instance_evidence WHERE instance_id=:i"
                    ), {"i": r["objectId"]}).scalar_one()
                    if ev == 0:
                        res.add("V8", "实例缺少证据锚点", nid, severity="warning")
                except Exception as exc:
                    res.add("V8", f"实例完整性查询异常，已降级: {exc}", nid,
                            severity="warning")

        # V9 一致性：同名不同对象、同名不同本体、关系端点类型白名单
        label_objects: dict[str, int] = {}
        for nid in live_ids:
            r = resolved_of(nid)
            if not r or r["objectType"] != "instance":
                continue
            label = str(node_map.get(nid, {}).get("label") or "").strip()
            if not label:
                continue
            if label in label_objects and label_objects[label] != r["objectId"]:
                res.add("V9", f"同一主名「{label}」绑定到不同实例，存在一致性冲突", nid)
            label_objects[label] = int(r["objectId"])
            meta = instance_meta.get(nid)
            if not meta:
                continue
            others = db.execute(text(
                "SELECT id, ontology_node_id FROM instance WHERE label=:l AND id<>:i"
            ), {"l": label, "i": r["objectId"]}).mappings().all()
            for other in others:
                if other["ontology_node_id"] != meta["ontologyNodeId"]:
                    res.add("V9", f"主名「{label}」在知识库中归属不同本体节点", nid,
                            severity="warning")
                    break
        for e in edges:
            if e.get("deleted"):
                continue
            s, t = str(e.get("source") or ""), str(e.get("target") or "")
            rs, rt = resolved_of(s), resolved_of(t)
            if not rs or not rt:
                continue
            if frozenset((rs["objectType"], rt["objectType"])) not in _ALLOWED_EDGE_PAIRS:
                res.add("V9", f"关系端点类型不被允许: {rs['objectType']}→{rt['objectType']}",
                        f"{s}->{t}", severity="warning")

        # V11 跨版本一致性：同 doc_no+revision 下同名实例的英文名/定义/密级应一致
        for nid in live_ids:
            r = resolved_of(nid)
            if not r or r["objectType"] != "instance":
                continue
            meta = instance_meta.get(nid)
            if not meta or not meta["label"]:
                continue
            try:
                cur = db.execute(text(
                    "SELECT dv.id AS version_id, d.doc_no, d.revision_no "
                    "FROM instance i LEFT JOIN document_version dv ON dv.id=i.version_id "
                    "LEFT JOIN document d ON d.id=dv.document_id WHERE i.id=:i"
                ), {"i": r["objectId"]}).mappings().first()
                if not cur or not cur["version_id"]:
                    continue
                # revision_no 可能为 NULL，SQL 中 = NULL 永不成立；用 IS 兼容空版本
                others = db.execute(text(
                    "SELECT i.id, i.label_en, i.definition, i.classification "
                    "FROM instance i JOIN document_version dv ON dv.id=i.version_id "
                    "JOIN document d ON d.id=dv.document_id "
                    "WHERE d.doc_no IS :dn AND d.revision_no IS :rn AND i.label=:l AND i.id<>:i"
                ), {"dn": cur["doc_no"], "rn": cur["revision_no"],
                    "l": meta["label"], "i": r["objectId"]}).mappings().all()
                for other in others:
                    if (str(other["label_en"] or "").strip() != meta["labelEn"]
                            or str(other["definition"] or "").strip() != meta["definition"]):
                        res.add("V11", f"同版本同名实例的属性不一致（instance#{other['id']}）",
                                nid, severity="warning")
                        break
            except Exception as exc:
                res.add("V11", f"跨版本一致性查询异常，已降级: {exc}", nid,
                        severity="warning")

    res.finalize()
    return res


def validate_or_raise(db: Session, nodes: list[dict], edges: list[dict],
                      view_code: str | None = None) -> EditValidationResult:
    """校核并在存在 error 时抛 42200。"""
    res = validate_edits(db, nodes, edges, view_code)
    if not res.conforms:
        raise ContractViolationError(
            f"实例数据校核未通过（{len(res.violations)} 项）", violations=res.violations)
    return res

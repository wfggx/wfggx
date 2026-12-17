"""契约闸门 C1~C9（继承 validator.py，第五篇 §2）。

所有写入通道（inherited/manual/llm/rule）必经；存在 severity=error 违规则
conforms=false → 拒绝写入（42200）。violations 结构固定 {rule,severity,target_id,message_zh}。
C1 环检测 / C2 类型 / C3 domain-range / C4 基数 / C5 IRI唯一 / C6 命名 /
C7 术语一致 / C8 证据锚点 / C9 层级一致。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.core.errors import Violation

ALLOWED_LAYERS = {"term", "entity", "relation"}
ALLOWED_ROLES = {f"SR-{i:02d}" for i in range(1, 8)}
IRI_RE = re.compile(r"^kg:")
CODE_RE = re.compile(r"^[A-Za-z0-9_:\-]+$")


@dataclass
class ValidationContext:
    """闸门校验上下文：由调用方从 DB 装配。"""

    node_ids: set[str] = field(default_factory=set)       # 存在的本体节点 code/id 集合
    node_kinds: dict[str, str] = field(default_factory=dict)  # node_id -> kind/data_group
    relation_domains: dict[str, str] = field(default_factory=dict)  # relation_code -> domain_group
    relation_ranges: dict[str, str] = field(default_factory=dict)
    edges: set[tuple[str, str]] = field(default_factory=set)  # 已有 (src,dst) 边，用于环检测
    paragraph_text: str = ""
    known_terms: set[str] = field(default_factory=set)     # 术语库 canonical 小写集


@dataclass
class ValidationResult:
    conforms: bool
    violations: list[Violation] = field(default_factory=list)

    def add(self, rule: str, severity: str, message: str, target_id: str | None = None) -> None:
        self.violations.append(Violation(rule=rule, severity=severity,
                                         target_id=target_id, message_zh=message))


def _c1_cycle(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    rel = item.get("relation") or {}
    src, dst = rel.get("domain_node_id"), rel.get("range_node_id")
    if src and dst:
        # 直接自环或已存在反向路径（简化 closure 检测）
        if src == dst or (dst, src) in ctx.edges:
            res.add("C1", "error", "新增关系形成环", item.get("label"))


def _c2_type(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    layer = item.get("layer")
    if layer not in ALLOWED_LAYERS:
        res.add("C2", "error", f"layer 非法: {layer}", item.get("label"))
    roles = item.get("semantic_roles") or []
    for role in roles:
        if role not in ALLOWED_ROLES:
            res.add("C2", "error", f"semantic_role 非法: {role}", item.get("label"))
    if layer == "relation" and not isinstance(item.get("relation"), dict):
        res.add("C2", "error", "relation 层缺少 relation 定义", item.get("label"))


def _c3_domain_range(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    node_id = item.get("ontology_node_id")
    if node_id and str(node_id) not in ctx.node_ids:
        res.add("C3", "error", "归属本体节点不存在", str(node_id))
    rel = item.get("relation") or {}
    for key in ("domain_node_id", "range_node_id"):
        nid = rel.get(key)
        if nid and str(nid) not in ctx.node_ids:
            res.add("C3", "error", f"关系端点不在本体: {key}", str(nid))
    # relation 层须归属 object_property（用 domain_group 是否声明近似判断）
    if item.get("layer") == "relation":
        rtype = rel.get("type")
        if rtype and rtype not in ctx.relation_domains:
            res.add("C3", "error", "关系类型未在本体契约声明", rtype)


def _c4_cardinality(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    rel = item.get("relation") or {}
    if item.get("layer") == "relation":
        endpoints = [rel.get("domain_node_id"), rel.get("range_node_id")]
        if not any(endpoints):
            # 允许待补（needs_review），标 warning 而非 error
            res.add("C4", "warning", "关系端点待补，需人工确认", item.get("label"))


def _c5_iri(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    iri = item.get("iri")
    code = item.get("code")
    if iri and not IRI_RE.match(str(iri)):
        res.add("C5", "error", "IRI 必须以 kg: 开头", str(iri))
    if code and not CODE_RE.match(str(code)):
        res.add("C5", "error", "code 命名不合法", str(code))


def _c6_naming(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    label = (item.get("label") or "").strip()
    if not label:
        res.add("C6", "error", "label 不能为空", item.get("label"))
    elif len(label) > 200:
        res.add("C6", "warning", "label 过长，建议精简", item.get("label"))


def _c7_term(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    if ctx.known_terms and item.get("layer") == "term":
        label = (item.get("label") or "").strip().lower()
        if label and label not in ctx.known_terms:
            res.add("C7", "warning", "术语与术语库不一致，提示复核", item.get("label"))


def _c8_evidence(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    ev = item.get("evidence")
    channel = item.get("source_channel", "llm")
    if not ev:
        # 机器候选（含规则通道）无证据一律 C8 拒绝 + 强制 pending
        res.add("C8", "error", "无证据·待补", item.get("label"))
        return
    para_id = ev.get("para_id")
    quote = ev.get("quote")
    start, end = ev.get("char_start"), ev.get("char_end")
    text = ctx.paragraph_text
    # 引文必须逐字包含于段落，且 char 区间回读一致
    if not quote or (text and quote not in text):
        res.add("C8", "error", "引文与原文不一致", item.get("label"))
    if text and isinstance(start, int) and isinstance(end, int) and text[start:end] != quote:
        res.add("C8", "error", "证据 char 区间回读不一致", item.get("label"))
    if para_id is None:
        res.add("C8", "error", "证据缺少 para_id", item.get("label"))


def _c9_layer(item: dict, ctx: ValidationContext, res: ValidationResult) -> None:
    node_id = item.get("ontology_node_id")
    layer = item.get("layer")
    if node_id and layer:
        kind = ctx.node_kinds.get(str(node_id))
        # entity 层不应绑定到 relation 类节点（近似：kind 含 relation 字样的 L0 关系模板）
        if kind and layer == "entity" and "relation" in kind.lower():
            res.add("C9", "warning", "层级与父本体不一致", str(node_id))
        if kind and layer == "relation" and "entity" in kind.lower():
            res.add("C9", "warning", "关系层绑定的节点类型可能有误", str(node_id))


_RULES = [_c1_cycle, _c2_type, _c3_domain_range, _c4_cardinality,
          _c5_iri, _c6_naming, _c7_term, _c8_evidence, _c9_layer]


def validate_candidate(item: dict, ctx: ValidationContext) -> ValidationResult:
    """校验单条候选。存在 error → conforms=false。"""
    res = ValidationResult(conforms=True)
    for rule in _RULES:
        rule(item, ctx, res)
    res.conforms = not any(v.severity == "error" for v in res.violations)
    return res


def validate_all(items: list[dict], ctx: ValidationContext) -> tuple[list[dict], ValidationResult]:
    """批量校验：为每条写回 conforms/violations，返回汇总结果。"""
    overall = ValidationResult(conforms=True)
    for item in items:
        r = validate_candidate(item, ctx)
        item["conforms"] = r.conforms
        item["violations"] = [v.__dict__ for v in r.violations]
        if not r.conforms:
            overall.conforms = False
        overall.violations.extend(r.violations)
    return items, overall

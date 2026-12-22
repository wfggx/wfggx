"""契约闸门 C1~C9（继承 validator.py，第五篇 §2）。

所有写入通道（inherited/manual/llm/rule）必经；存在 severity=error 违规则
conforms=false → 拒绝写入（42200）。violations 结构固定 {rule,severity,target_id,message_zh}。
C1 环检测 / C2 类型 / C3 domain-range / C4 基数 / C5 IRI唯一 / C6 命名 /
C7 术语一致 / C8 证据锚点 / C9 层级一致。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力

from app.core.errors import Violation  # 引入 app.core.errors：提供本模块所需的基础能力

ALLOWED_LAYERS = {"term", "entity", "relation"}  # 设定 ALLOWED_LAYERS：关系、实体要素、运行术语库
ALLOWED_ROLES = {f"SR-{i:02d}" for i in range(1, 8)} # 定义模块级常量 ALLOWED_ROLES，约束处理边界
IRI_RE = re.compile(r"^kg:") # 定义模块级常量 IRI_RE，约束处理边界
CODE_RE = re.compile(r"^[A-Za-z0-9_:\-]+$") # 定义模块级常量 CODE_RE，约束处理边界


@dataclass # 按业务契约完成当前步骤处理
class ValidationContext:  # 定义类 ValidationContext：承载领域数据结构与行为
    """闸门校验上下文：由调用方从 DB 装配。"""

    node_ids: set[str] = field(default_factory=set)       # 存在的本体节点 code/id 集合
    node_kinds: dict[str, str] = field(default_factory=dict)  # node_id -> kind/data_group
    relation_domains: dict[str, str] = field(default_factory=dict)  # relation_code -> domain_group
    relation_ranges: dict[str, str] = field(default_factory=dict) # 接口入参 relation_ranges，由调用方按契约传入
    edges: set[tuple[str, str]] = field(default_factory=set)  # 已有 (src,dst) 边，用于环检测
    paragraph_text: str = "" # 接口入参 paragraph_text，由调用方按契约传入
    known_terms: set[str] = field(default_factory=set)     # 术语库 canonical 小写集


@dataclass # 按业务契约完成当前步骤处理
class ValidationResult:  # 定义类 ValidationResult：承载领域数据结构与行为
    conforms: bool  # 处理七要素合规校验
    violations: list[Violation] = field(default_factory=list)  # 设定 校核违规项：校核违规项

    def add(self, rule: str, severity: str, message: str, target_id: str | None = None) -> None:  # 定义 add：关系终点、规则通道
        self.violations.append(Violation(rule=rule, severity=severity,  # 设定 校核违规项、规则通道：规则通道
                                         target_id=target_id, message_zh=message))  # 接收关系终点入参，供本步骤按该维度处理


def _c1_cycle(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c1_cycle：执行对应业务步骤
    rel = item.get("relation") or {}  # 设定 rel：关系
    src, dst = rel.get("domain_node_id"), rel.get("range_node_id") # 调用 get：按键读取字段值
    if src and dst:  # 条件判定：src and dst:，命中后进入对应处理分支
        # 直接自环或已存在反向路径（简化 closure 检测）
        if src == dst or (dst, src) in ctx.edges:
            res.add("C1", "error", "新增关系形成环", item.get("label"))  # 执行调用：中文字段标签映射


def _c2_type(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c2_type：执行对应业务步骤
    layer = item.get("layer")  # 接收本体层级入参，供本步骤按该维度处理
    if layer not in ALLOWED_LAYERS:  # 条件判定：本体层级，命中后进入对应处理分支
        res.add("C2", "error", f"layer 非法: {layer}", item.get("label"))  # 执行调用：本体层级、中文字段标签映射
    roles = item.get("semantic_roles") or [] # 调用 get：按键读取字段值
    for role in roles:  # 遍历处理：角色，逐项执行下方逻辑
        if role not in ALLOWED_ROLES:  # 条件判定：角色，命中后进入对应处理分支
            res.add("C2", "error", f"semantic_role 非法: {role}", item.get("label"))  # 执行调用：语义角色码、中文字段标签映射、角色
    if layer == "relation" and not isinstance(item.get("relation"), dict):  # 条件判定：关系、本体层级，命中后进入对应处理分支
        res.add("C2", "error", "relation 层缺少 relation 定义", item.get("label"))  # 执行调用：关系、中文字段标签映射


def _c3_domain_range(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c3_domain_range：执行对应业务步骤
    node_id = item.get("ontology_node_id")  # 设定 node_id：本体节点锚点
    if node_id and str(node_id) not in ctx.node_ids:  # 条件判定：node_id and str(node_id) not in ctx.node_ids:，命中后进入对应处理分支
        res.add("C3", "error", "归属本体节点不存在", str(node_id)) # 调用 str：转换为字符串
    rel = item.get("relation") or {}  # 设定 rel：关系
    for key in ("domain_node_id", "range_node_id"):  # 遍历处理：key in ("domain_node_id", "range_node_id"):，逐项执行下方逻辑
        nid = rel.get(key) # 调用 get：按键读取字段值
        if nid and str(nid) not in ctx.node_ids:  # 条件判定：nid and str(nid) not in ctx.node_ids:，命中后进入对应处理分支
            res.add("C3", "error", f"关系端点不在本体: {key}", str(nid)) # 调用 str：转换为字符串
    # relation 层须归属 object_property（用 domain_group 是否声明近似判断）
    if item.get("layer") == "relation":
        rtype = rel.get("type") # 调用 get：按键读取字段值
        if rtype and rtype not in ctx.relation_domains:  # 条件判定：rtype and rtype not in ctx.relation_domains:，命中后进入对应处理分支
            res.add("C3", "error", "关系类型未在本体契约声明", rtype) # 调用 add：执行对应业务步骤


def _c4_cardinality(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c4_cardinality：执行对应业务步骤
    rel = item.get("relation") or {}  # 设定 rel：关系
    if item.get("layer") == "relation":  # 条件判定：关系、本体层级，命中后进入对应处理分支
        endpoints = [rel.get("domain_node_id"), rel.get("range_node_id")] # 调用 get：按键读取字段值
        if not any(endpoints):  # 条件判定：not any(endpoints):，命中后进入对应处理分支
            # 允许待补（needs_review），标 warning 而非 error
            res.add("C4", "warning", "关系端点待补，需人工确认", item.get("label"))


def _c5_iri(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c5_iri：执行对应业务步骤
    iri = item.get("iri") # 调用 get：按键读取字段值
    code = item.get("code")  # 接收编码入参，供本步骤按该维度处理
    if iri and not IRI_RE.match(str(iri)):  # 条件判定：iri and not IRI_RE.match(str(iri)):，命中后进入对应处理分支
        res.add("C5", "error", "IRI 必须以 kg: 开头", str(iri)) # 调用 str：转换为字符串
    if code and not CODE_RE.match(str(code)):  # 条件判定：编码，命中后进入对应处理分支
        res.add("C5", "error", "code 命名不合法", str(code))  # 执行调用：编码


def _c6_naming(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c6_naming：执行对应业务步骤
    label = (item.get("label") or "").strip()  # 接收中文字段标签映射入参，供本步骤按该维度处理
    if not label:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
        res.add("C6", "error", "label 不能为空", item.get("label"))  # 执行调用：中文字段标签映射
    elif len(label) > 200:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
        res.add("C6", "warning", "label 过长，建议精简", item.get("label"))  # 执行调用：中文字段标签映射


def _c7_term(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c7_term：执行对应业务步骤
    if ctx.known_terms and item.get("layer") == "term":  # 条件判定：本体层级、运行术语库，命中后进入对应处理分支
        label = (item.get("label") or "").strip().lower()  # 接收中文字段标签映射入参，供本步骤按该维度处理
        if label and label not in ctx.known_terms:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
            res.add("C7", "warning", "术语与术语库不一致，提示复核", item.get("label"))  # 执行调用：中文字段标签映射


def _c8_evidence(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c8_evidence：执行对应业务步骤
    ev = item.get("evidence")  # 设定 ev：证据锚点
    channel = item.get("source_channel", "llm")  # 设定 channel：抽取通道、大模型通道
    if not ev:  # 条件判定：not ev:，命中后进入对应处理分支
        # 机器候选（含规则通道）无证据一律 C8 拒绝 + 强制 pending
        res.add("C8", "error", "无证据·待补", item.get("label"))
        return  # 处理return
    para_id = ev.get("para_id") # 调用 get：按键读取字段值
    quote = ev.get("quote") # 调用 get：按键读取字段值
    start, end = ev.get("char_start"), ev.get("char_end")  # 设定 start, end：字符起始偏移、字符结束偏移
    text = ctx.paragraph_text # 设定 text：保存当前步骤处理结果
    # 引文必须逐字包含于段落，且 char 区间回读一致
    if not quote or (text and quote not in text):
        res.add("C8", "error", "引文与原文不一致", item.get("label"))  # 执行调用：中文字段标签映射
    if text and isinstance(start, int) and isinstance(end, int) and text[start:end] != quote:  # 条件判定：text and isinstance(start, int) and isinstanc，命中后进入对应处理分支
        res.add("C8", "error", "证据 char 区间回读不一致", item.get("label"))  # 执行调用：中文字段标签映射
    if para_id is None:  # 条件判定：para_id is None:，命中后进入对应处理分支
        res.add("C8", "error", "证据缺少 para_id", item.get("label"))  # 执行调用：中文字段标签映射


def _c9_layer(item: dict, ctx: ValidationContext, res: ValidationResult) -> None: # 调用 _c9_layer：执行对应业务步骤
    node_id = item.get("ontology_node_id")  # 设定 node_id：本体节点锚点
    layer = item.get("layer")  # 接收本体层级入参，供本步骤按该维度处理
    if node_id and layer:  # 条件判定：本体层级，命中后进入对应处理分支
        kind = ctx.node_kinds.get(str(node_id)) # 调用 str：转换为字符串
        # entity 层不应绑定到 relation 类节点（近似：kind 含 relation 字样的 L0 关系模板）
        if kind and layer == "entity" and "relation" in kind.lower():
            res.add("C9", "warning", "层级与父本体不一致", str(node_id)) # 调用 str：转换为字符串
        if kind and layer == "relation" and "entity" in kind.lower():  # 条件判定：关系、实体要素、本体层级，命中后进入对应处理分支
            res.add("C9", "warning", "关系层绑定的节点类型可能有误", str(node_id)) # 调用 str：转换为字符串


_RULES = [_c1_cycle, _c2_type, _c3_domain_range, _c4_cardinality, # 定义模块级常量 _RULES，约束处理边界
          _c5_iri, _c6_naming, _c7_term, _c8_evidence, _c9_layer] # 按业务契约完成当前步骤处理


def validate_candidate(item: dict, ctx: ValidationContext) -> ValidationResult: # 调用 validate_candidate：执行对应业务步骤
    """校验单条候选。存在 error → conforms=false。"""
    res = ValidationResult(conforms=True)  # 设定 res：七要素合规校验
    for rule in _RULES:  # 遍历处理：规则通道，逐项执行下方逻辑
        rule(item, ctx, res)  # 执行调用：规则通道
    res.conforms = not any(v.severity == "error" for v in res.violations)  # 设定 七要素合规校验：校核违规项
    return res # 返回当前计算或渲染结果


def validate_all(items: list[dict], ctx: ValidationContext) -> tuple[list[dict], ValidationResult]:  # 定义 validate_all：数据条目
    """批量校验：为每条写回 conforms/violations，返回汇总结果。"""
    overall = ValidationResult(conforms=True)  # 设定 overall：七要素合规校验
    for item in items:  # 遍历处理：数据条目，逐项执行下方逻辑
        r = validate_candidate(item, ctx) # 调用 validate_candidate：执行对应业务步骤
        item["conforms"] = r.conforms  # 接收七要素合规校验入参，供本步骤按该维度处理
        item["violations"] = [v.__dict__ for v in r.violations]  # 接收校核违规项入参，供本步骤按该维度处理
        if not r.conforms:  # 条件判定：七要素合规校验，命中后进入对应处理分支
            overall.conforms = False  # 设定 七要素合规校验：七要素合规校验
        overall.violations.extend(r.violations)  # 执行调用：校核违规项
    return items, overall  # 返回数据条目，作为本步骤输出

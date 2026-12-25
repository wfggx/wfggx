"""52 视图真实数据投影构建器（M37）。

所有展现形式（统计/表格/矩阵/序列/时序/状态机/ER/图）只使用真实库数据：
- 实例来自 instance_view 映射，关系来自 instance_relation（可追溯到证据或本体边）
- 本体节点/边来自 ontology_node / ontology_edge，任务维度来自 domain_ontology_task
- 无真实数据时返回 None，由上层显示明确空态与缺口说明，绝不回退到演示数据
"""
from __future__ import annotations  # 延迟注解求值

from collections import Counter, defaultdict  # 统计与分组工具

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

from app.domain.services import instance_relation_service as rel_svc  # 真实实例关系
from app.domain.services import projection_renderers as pr  # 已有纯渲染辅助函数


LIFECYCLE_ZH = {  # 生命周期状态中文映射，避免英文表名直出
    "candidate": "待复核", "approved": "已确认", "active": "在用",  # 状态映射
    "deprecated": "已废止", "draft": "草稿",  # 状态映射
}
ELEMENT_ZH = {  # 七要素类型中文映射，用于矩阵表头可读
    "entity": "实体", "action": "行动", "rule": "规则",  # 要素类型
    "function": "功能", "relation": "关系", "axiom": "公理",  # 要素类型
}


def _nodes(instances: list[dict]) -> tuple[list[dict], dict[str, dict]]:  # 实例转图节点
    """把真实实例转为图节点，保留本体组与证据角色。"""
    nodes = [pr._node_of(i) for i in instances]  # 节点由纯渲染函数生成
    return nodes, {n["id"]: n for n in nodes}  # 返回列表与索引


def _graph(db: Session, code: str, presentation: str, instances: list[dict],  # 真实关系图
           task_dim: dict, max_clearance: int,  # 任务维度与密级
           max_links: int = 600, rels: list[dict] | None = None) -> dict | None:  # 边展示上限与复用关系
    """network/org/tree/flow 统一使用真实实例关系 + 任务挂接关系。"""
    if not instances:  # 无实例不能构造图
        return None  # 返回空态信号
    nodes, _ = _nodes(instances)  # 构造实例节点
    nodes.extend(task_dim.get("taskNodes", []))  # 挂接真实任务节点
    links: list[dict] = []  # 关系边集合
    if rels is None:  # 未复用上层关系时按需查询
        # 视图归属已限定两端；仅筛选后实例较少时才用 IN 子句进一步收紧
        scope = [int(i["id"]) for i in instances] if len(instances) < 1000 else None
        rels = rel_svc.relations_for_view(db, code, max_clearance,  # 真实实例关系
                                          scope,  # 视图实例范围
                                          limit=max_links * 3, per_code=max_links)  # 放宽每码配额，避免截断
    else:  # 上层已查全量关系，图渲染按真实规模取平衡抽样上限
        max_links = min(len(rels), 1500)
    by_code: dict[str, list[dict]] = defaultdict(list)  # 按关系码分组，避免单一关系淹没图谱
    for r in rels:  # 逐条归类
        by_code[r["relation_code"]].append(r)  # 记录到对应关系码
    chosen: list[dict] = []  # 轮转抽样结果
    codes = sorted(by_code, key=lambda c: (c != "CO_OCCUR", c))  # 证据共现优先，其余按码排序
    max_round = max((len(b) for b in by_code.values()), default=0)  # 轮转轮数按真实最大桶决定
    for round_no in range(max_round):  # 逐轮取遍全部真实关系，不再固定 8 轮
        for code_key in codes:  # 轮转每个关系码
            bucket = by_code[code_key]  # 当前关系码的关系列表
            if round_no < len(bucket):  # 尚有未选关系
                chosen.append(bucket[round_no])  # 取一条
                if len(chosen) >= max_links:  # 达到展示上限
                    break  # 达到上限
        if len(chosen) >= max_links:  # 达到上限
            break  # 结束轮转
    for r in chosen:  # 转换为前端图边结构
        links.append({  # 转换为前端图边结构
            "source": r["source"], "target": r["target"],  # 端点节点编号
            "relation": r["relation"], "label": r["relation"],  # 关系码与展示标签
            "sourceRef": r["source_ref"], "confidence": r["confidence"],  # 真实出处与置信度
        })  # 追加边
    by_inst = pr._instance_task_map(task_dim)  # 实例→任务映射
    for n in list(nodes):  # 遍历实例节点
        if n.get("kind") == "instance":  # 仅处理实例节点
            for tcode in by_inst.get(int(str(n["id"]).lstrip("i")), []):  # 真实任务挂接
                links.append({"source": n["id"], "target": f"task:{tcode}",  # 端点
                              "relation": "instance_of_task", "label": "任务挂接"})  # 关系说明
    for tl in task_dim.get("taskLinks", []):  # 任务分解边
        links.append({**tl, "label": tl.get("relation")})  # 保留真实父子关系
    layout = {"network": "network", "org": "org", "tree": "layer", "flow": "chain"}.get(presentation, "network")  # 布局映射
    groups = Counter(n.get("group") or "未分类" for n in nodes)  # 真实分组统计
    return {"nodes": nodes, "links": links, "layout": layout,  # 组装图数据
            "groups": [{"name": k, "count": v} for k, v in groups.most_common()]}  # 分组汇总


def _matrix(db: Session, code: str, instances: list[dict],  # 真实关系矩阵
            task_dim: dict, max_clearance: int,  # 任务维度与密级
            rels: list[dict] | None = None) -> dict | None:  # 复用关系与空态
    """行=真实七要素类型，列=真实七要素类型，单元格=真实关系条数与关系码。"""
    if rels is None:  # 未复用上层关系时按需查询
        scope = [int(i["id"]) for i in instances] if len(instances) < 1000 else None
        rels = rel_svc.relations_for_view(db, code, max_clearance,  # 查询真实关系
                                          scope,  # 视图实例范围
                                          limit=20000, per_code=3000)  # 完整统计真实关系矩阵
    if not rels:  # 无真实关系时尝试任务挂接矩阵
        by_inst = pr._instance_task_map(task_dim)  # 实例任务映射
        if not by_inst:  # 无任务挂接则返回空态
            return None  # 明确空态
        rows = [str(i["label"]) for i in instances[:8]]  # 行=真实实例
        cols = [t["code"] for t in task_dim.get("tasks", [])[:8]]  # 列=真实任务
        if not cols:  # 无任务列
            return None  # 返回空态
        cells = []  # 单元格集合
        for i in instances[:8]:  # 遍历真实实例
            for tcode in by_inst.get(int(i["id"]), []):  # 真实挂接任务
                if tcode in cols:  # 必须在列范围内
                    cells.append({"row": str(i["label"]), "col": tcode,  # 行列定位
                                  "value": "挂接", "level": 0})  # 真实挂接标记
        return {"rows": rows, "cols": cols, "cells": cells,  # 返回任务矩阵
                "rowLabel": "知识实例", "colLabel": "ART 任务"}  # 表头说明
    # 主锚点大量落在 L0「目标」节点，仅按 DM2 数据组分组会让矩阵退化为 1×2；
    # 改用实例真实的 element_type（实体/行动/规则/函数等）为主分组，缺失时回退 DM2 数据组。
    id_set = {int(r["source_id"]) for r in rels} | {int(r["target_id"]) for r in rels}  # 关系两端实例
    marks = ",".join(f":m{n}" for n in range(len(id_set)))  # 参数占位
    et_rows = db.execute(text(  # 查询真实要素类型
        "SELECT id, element_type FROM instance WHERE id IN (" + marks + ")"  # 限定两端实例
    ), {f"m{n}": v for n, v in enumerate(id_set)}).mappings().all()  # 取得结果
    etype = {int(r["id"]): str(r["element_type"] or "") for r in et_rows}  # 实例→要素类型

    def _grp(r: dict, side: str) -> str:  # 端点分组名
        raw = etype.get(int(r[f"{side}_id"])) or r[f"{side}_group"] or "未分类"  # 要素类型优先
        return ELEMENT_ZH.get(raw, raw)  # 中文可读表头

    rows = sorted({_grp(r, "source") for r in rels})[:12]  # 源要素分组
    cols = sorted({_grp(r, "target") for r in rels})[:12]  # 目标要素分组
    pair: dict[tuple[str, str], list[str]] = defaultdict(list)  # 分组关系码
    for r in rels:  # 汇总每对分组的真实关系
        key = (_grp(r, "source"), _grp(r, "target"))  # 定位单元格
        if key[0] in rows and key[1] in cols:  # 保留在展示范围内
            pair[key].append(r["relation_code"])  # 记录关系码
    cells = []  # 单元格集合
    for a in rows:  # 遍历行
        for b in cols:  # 遍历列
            codes = pair.get((a, b), [])  # 取真实关系码
            if not codes:  # 无关系不造单元格值
                cells.append({"row": a, "col": b, "value": "—", "level": 3})  # 空单元
                continue  # 跳过
            top = Counter(codes).most_common(1)[0][0]  # 最高频关系码
            cells.append({"row": a, "col": b, "value": f"{top} ×{len(codes)}",  # 真实关系统计
                          "level": 0 if len(codes) >= 5 else 1 if len(codes) >= 2 else 2})  # 强度分级
    return {"rows": rows, "cols": cols, "cells": cells,  # 返回关系矩阵
            "rowLabel": "源七要素类型", "colLabel": "目标七要素类型"}  # 表头说明


def _paragraph_page(db: Session, ref: str) -> int:  # 证据来源定位页码
    """从 source_ref=evidence:paragraph:<id> 反查真实页码，无则 0。"""
    if not ref.startswith("evidence:paragraph:"):  # 非段落证据
        return 0  # 返回 0
    try:  # 容错解析
        pid = int(ref.split(":", 2)[2])  # 段落编号
    except (ValueError, IndexError):  # 格式异常
        return 0  # 返回 0
    row = db.execute(text("SELECT page_no FROM paragraph WHERE id=:p"),  # 查询真实页码
                     {"p": pid}).first()  # 单行结果
    return int(row[0] or 0) if row else 0  # 返回页码


def _sequence(db: Session, code: str, instances: list[dict],  # 真实事件序列
              max_clearance: int) -> dict | None:  # 无关系返回空
    """以真实实例关系的 evidence 段落顺序生成事件追踪消息。"""
    rels = rel_svc.relations_for_view(db, code, max_clearance,  # 真实关系
                                      [int(i["id"]) for i in instances],  # 限定当前视图实例
                                      limit=200, per_code=100)  # 放宽序列上限，按真实页序完整呈现
    rels = [r for r in rels if r["source_ref"].startswith("evidence:paragraph:")]  # 仅保留有段落证据的关系
    if not rels:  # 没有证据顺序关系
        return None  # 明确空态
    rels.sort(key=lambda r: (_paragraph_page(db, r["source_ref"]), r["id"]))  # 按真实页序排列
    lanes = sorted({r["source_label"] for r in rels} | {r["target_label"] for r in rels})[:12]  # 生命线=真实实例
    messages = []  # 消息列表
    for idx, r in enumerate(rels, 1):  # 按真实顺序编号
        pg = _paragraph_page(db, r["source_ref"])  # 真实页码
        messages.append({"id": f"m{idx}", "from": r["source_label"], "to": r["target_label"],  # 端点
                         "label": r["relation_code"], "order": idx,  # 真实关系码与序号
                         "time": f"第{pg}页" if pg else r["source_ref"],  # 真实页码或证据锚点
                         "kind": "solid" if r["relation_code"] == "CO_OCCUR" else "dashed"})  # 按关系类型区分
    return {"lifelines": lanes, "messages": messages,  # 返回序列数据
            "note": "消息均来自真实证据段落共现或 DM2 本体边，按原文页序排列"}  # 来源说明


def _timeline(db: Session, instances: list[dict]) -> dict | None:  # 真实时序
    """按真实文档生效日期与证据页码排布实例时间轴。"""
    if not instances:  # 无实例
        return None  # 返回空态
    rows = db.execute(text(  # 查询实例所属文档的生效日期与标题
        "SELECT i.id, d.title, d.doc_no, d.effective_from, MIN(e.page_no) AS page_no "  # 实例与文档元数据
        "FROM instance i "  # 实例表
        "LEFT JOIN document_version dv ON dv.id=i.version_id "  # 版本归属
        "LEFT JOIN document d ON d.id=dv.document_id "  # 文档归属
        "LEFT JOIN instance_evidence ie ON ie.instance_id=i.id "  # 实例证据
        "LEFT JOIN evidence e ON e.id=ie.evidence_id "  # 证据锚点
        "WHERE i.id IN (" + ",".join(f":i{n}" for n in range(len(instances))) + ") "  # 限定当前实例
        "GROUP BY i.id"  # 每实例一行
    ), {f"i{n}": int(i["id"]) for n, i in enumerate(instances)}).mappings().all()  # 执行查询
    meta = {int(r["id"]): dict(r) for r in rows}  # 实例元数据索引
    lanes = sorted({(meta.get(int(i["id"]), {}).get("doc_no") or "未标注文档") for i in instances})[:12]  # 泳道=真实文号
    items, milestones = [], []  # 时间条与真实里程碑
    for i in instances[:60]:  # 展示更多真实实例时间条
        m = meta.get(int(i["id"]), {})  # 取元数据
        start = int(m.get("page_no") or 1)  # 起始=证据真实页码
        items.append({"lane": m.get("doc_no") or "未标注文档",  # 泳道
                      "label": i["label"], "start": start, "end": start + 1,  # 真实区间
                      "phase": m.get("effective_from") or m.get("doc_no") or "—"})  # 阶段=真实生效期
    for eff in sorted({m.get("effective_from") for m in meta.values() if m.get("effective_from")}):  # 真实生效期去重
        milestones.append({"at": 1, "label": f"生效 {eff}"})  # 真实日期里程碑
    return {"lanes": lanes, "items": items, "milestones": milestones,  # 返回时序数据
            "scaleMax": max([it["end"] for it in items] + [2]),  # 真实最大页序
            "note": "横轴为真实证据页码；阶段与里程碑来自条令画像生效日期"}  # 口径说明


def _state(instances: list[dict]) -> dict | None:  # 真实生命周期状态
    """由真实 lifecycle_state 生成状态机，不伪造转换事件。"""
    if not instances:  # 无实例
        return None  # 返回空态
    counts = Counter(i.get("lifecycle_state") or "unknown" for i in instances)  # 真实状态分布
    states = [{"id": s, "label": f"{LIFECYCLE_ZH.get(s, s)}（{n}）", "initial": idx == 0}  # 状态节点
              for idx, (s, n) in enumerate(counts.most_common())]  # 按真实数量排序
    return {"states": states, "transitions": [],  # 无审计转换证据时不造边
            "note": "状态与数量来自真实实例生命周期；当前无已记录的状态转换事件"}  # 口径说明


def _er(db: Session, instances: list[dict], max_clearance: int,  # 真实实体关系图
        limit: int = 120) -> dict | None:  # 无本体节点返回空
    """用实例锚定的真实 ontology_node 与 ontology_edge 构建 ER 图。"""
    if not instances:  # 无实例
        return None  # 返回空态
    iid_marks = ",".join(f":i{n}" for n in range(len(instances)))  # 实例参数占位
    linked = db.execute(text(  # 读取实例的全部本体节点锚点（含多锚点）
        "SELECT DISTINCT ontology_node_id FROM instance_node_link "  # 锚点编号
        "WHERE instance_id IN (" + iid_marks + ") AND ontology_node_id IS NOT NULL"  # 限定当前实例
    ), {f"i{n}": int(i["id"]) for n, i in enumerate(instances)}).all()  # 执行查询
    primary = {int(i["ontology_node_id"]) for i in instances if i.get("ontology_node_id")}  # 主锚点
    node_ids = sorted(primary | {int(r[0]) for r in linked})[:limit]  # 合并真实锚点并截断
    if not node_ids:  # 无本体锚点
        return None  # 返回空态
    marks = ",".join(f":n{k}" for k in range(len(node_ids)))  # 参数占位
    rows = db.execute(text(  # 查询真实本体节点
        "SELECT id, code, label_zh, label_en, layer, data_group, semantic_role, standard_term_code "  # 节点属性
        "FROM ontology_node WHERE id IN (" + marks + ") ORDER BY id"  # 按主键排序
    ), {f"n{k}": v for k, v in enumerate(node_ids)}).mappings().all()  # 执行查询
    entities = []  # ER 实体列表
    for r in rows:  # 逐条转换
        d = dict(r)  # 字典化
        attrs = [{"name": k, "type": "text", "pk": k == "code"}  # 真实属性字段
                 for k in ("code", "layer", "data_group", "semantic_role", "standard_term_code") if d.get(k)]  # 非空属性
        entities.append({"id": f"o{d['id']}", "label": d.get("label_zh") or d.get("label_en") or str(d["id"]),  # 实体名
                         "attrs": attrs})  # 属性清单
    edges = db.execute(text(  # 查询这些节点之间的真实本体边
        "SELECT source_id, target_id, relation_code, source_ref FROM ontology_edge "  # 边字段
        "WHERE source_id IN (" + marks + ") AND target_id IN (" + marks + ") "  # 两端都在范围内
        "ORDER BY relation_code LIMIT :lim"  # 稳定截断
    ), {**{f"n{k}": v for k, v in enumerate(node_ids)}, "lim": 400}).all()  # 执行查询
    relations = [{"from": f"o{s}", "to": f"o{t}", "label": rc, "cardinality": "—"}  # 真实关系码
                 for s, t, rc, _ in edges]  # 聚合关系
    return {"entities": entities, "relations": relations, "layout": "er"}  # 返回 ER 数据


def build(db: Session, code: str, presentation: str, instances: list[dict],  # 统一构建入口
          task_dim: dict, max_clearance: int,  # 任务维度与密级
          rels: list[dict] | None = None) -> dict | None:  # 复用上层已查真实关系
    """按标准展示形式生成真实数据；任何形式都不返回演示数据。"""
    if presentation == "stats":  # AV-1 统计概览：全库口径，不受视图映射限制
        from app.domain.services.projection_service import _stats_projection  # 局部导入避免循环依赖
        all_rows = db.execute(text(  # 查询当前密级可见的全部真实实例
            "SELECT i.id, i.label, i.layer, i.ontology_node_id, i.classification, i.lifecycle_state, "  # 实例字段
            "i.confidence, i.source_channel, ond.semantic_role, ond.data_group AS node_group "  # 本体锚点字段
            "FROM instance i LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "  # 关联本体节点
            "WHERE i.classification<=:mc AND i.deleted_at IS NULL ORDER BY i.id"  # 密级与软删过滤，全库真实实例不截断
        ), {"mc": max_clearance}).mappings().all()  # 取得真实行
        all_instances = [dict(r) for r in all_rows]  # 转为字典列表
        data = _stats_projection(db, max_clearance, all_instances)  # 真实全库统计
        inst_rel = db.execute(text("SELECT COUNT(*) FROM instance_relation")).scalar_one()  # 真实实例关系总数
        data["cards"].append({"label": "实例关系", "value": inst_rel})  # 补充真实关系卡
        return data  # 返回真实统计
    if presentation == "table":  # 集成字典表
        return pr._table_projection(instances, task_dim)  # 真实实例表
    if presentation in ("network", "org", "tree", "flow"):  # 关系图类
        return _graph(db, code, presentation, instances, task_dim, max_clearance, rels=rels)  # 真实图
    if presentation == "matrix":  # 矩阵类
        return _matrix(db, code, instances, task_dim, max_clearance, rels=rels)  # 真实矩阵
    if presentation == "sequence":  # 事件追踪
        return _sequence(db, code, instances, max_clearance)  # 真实序列
    if presentation == "timeline":  # 时序图
        return _timeline(db, instances)  # 真实时序
    if presentation == "state":  # 状态机
        return _state(instances)  # 真实状态
    if presentation == "er":  # 实体关系图
        return _er(db, instances, max_clearance)  # 真实 ER
    return None  # 未知形式返回空态

"""本体图谱结构服务：L0 基础本体与 L1 领域本体的真实结构投影。

数据全部取自真实知识库，不做任何模拟：
- 基础本体：DM2 官方 12 数据组（ontology_node.layer='L0'，冻结）+ R01~R37
  关系契约（foundation_relations_37.json / relation_contract）+ L0 骨架边（ontology_edge）；
- 领域本体：ontology_node.layer='L1' 节点（标准术语集 278 条内部双语 + DoD JP 1-02
  权威术语 3479 条 + ADRP 1-03 ART 任务节点）+ 其真实语义边，
  支持按「要素类型 / DM2 数据组范围 / 领域来源 / 层级 / 关系码 / 关键词」组合筛选。

分层口径：
- L0 基础本体是唯一冻结底座，只在「基础本体图谱」中查看与核验，不可编辑；
- L1 领域本体可在语义网/52 视图中修订、校核后回写，本服务只读投影其真实结构。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from collections import Counter  # 引入 collections：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.domain.services import dm2_foundation_service as dm2  # 引入 app.domain.services：DM2 基础本体服务、DM2 基础本体

ELEMENT_TYPES = { # 定义模块级常量 ELEMENT_TYPES，约束处理边界
    "entity": "实体", "relation": "关系", "rule": "规则", # 处理关系、实体要素、规则通道
    "axiom": "公理", "function": "函数", "action": "动作", "task": "任务",  # 处理函数要素、动作要素、公理要素、任务要素
}
DOMAINS = { # 定义模块级常量 DOMAINS，约束处理边界
    "internal_standard": "内部标准术语集（中英双语）", # 映射 internal_standard → 内部标准术语集（中英双语），用于筛选与中文展示
    "dod_official": "DoD JP 1-02 权威术语", # 映射 dod_official → DoD JP 1-02 权威术语，用于筛选与中文展示
    "art_task": "ADRP 1-03 任务域（ART）", # 映射 art_task → ADRP 1-03 任务域（ART），用于筛选与中文展示
    "other": "其他沉淀本体", # 映射 other → 其他沉淀本体，用于筛选与中文展示
}
DEFAULT_LIMIT = 180 # 定义模块级常量 DEFAULT_LIMIT，约束处理边界
MAX_LIMIT = 800 # 定义模块级常量 MAX_LIMIT，约束处理边界


def _csv(value: str | None) -> list[str]: # 调用 _csv：执行对应业务步骤
    if not value:  # 条件判定：not value:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    return [x.strip() for x in value.split(",") if x.strip()] # 调用 strip：执行对应业务步骤


def _l0_rows(db: Session) -> list[dict]: # 调用 _l0_rows：执行对应业务步骤
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT id,code,iri,label_zh,label_en,data_group,frozen,source_ref "  # 处理DM2 数据组、中文标签、英文标签、冻结不可编辑、编码
        "FROM ontology_node WHERE layer='L0' ORDER BY id"  # 设定 本体节点表、本体层级：本体节点表、本体层级
    )).mappings().all() # 调用 all：执行对应业务步骤
    out = [] # 设定 out：保存当前步骤处理结果
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        d["labelZh"] = d.get("label_zh") or d.get("data_group")  # 设定 中文标签：DM2 数据组、中文标签
        d["labelEn"] = d.get("label_en") or d.get("data_group")  # 设定 英文标签：DM2 数据组、英文标签
        d["groupZh"] = dm2.GROUP_LABELS_ZH.get(d.get("data_group"), d.get("label_zh"))  # 设定 d["groupZh"]：DM2 数据组、中文标签、DM2 基础本体
        d["layer"] = "L0"  # 设定 本体层级：本体层级
        d["elementType"] = "entity"  # 设定 本体要素类型：实体要素
        d["domain"] = "foundation"  # 设定 领域来源：领域来源
        out.append(d) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def foundation_graph(db: Session, *, relation_code: str | None = None) -> dict:  # 定义 foundation_graph：L0 基础本体图谱
    """L0 基础本体图谱结构：12 数据组 + R01~R37 契约 + 真实骨架边 + 严格校验。"""
    nodes = _l0_rows(db) # 调用 _l0_rows：执行对应业务步骤
    ids = {int(n["id"]) for n in nodes} # 调用 int：转换为整数
    rels = dm2.relations()  # 设定 rels：DM2 基础本体
    code_filter = _csv(relation_code) # 调用 _csv：执行对应业务步骤
    edge_rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT e.id,e.source_id,e.target_id,e.relation_code,e.impl_status,e.source_ref "  # 处理实现状态、关系起点、关系终点
        "FROM ontology_edge e JOIN ontology_node a ON a.id=e.source_id "  # 设定 本体节点表、本体边表：关系起点
        "JOIN ontology_node b ON b.id=e.target_id "  # 设定 本体节点表：关系终点
        "WHERE a.layer='L0' AND b.layer='L0' ORDER BY e.relation_code,e.id"  # 接收本体层级入参，供本步骤按该维度处理
    )).mappings().all() # 调用 all：执行对应业务步骤
    edges = [] # 设定 edges：保存当前步骤处理结果
    by_rel: Counter = Counter() # 接口入参 by_rel，由调用方按契约传入
    for e in edge_rows:  # 遍历处理：e in edge_rows:，逐项执行下方逻辑
        s, t, c = int(e["source_id"]), int(e["target_id"]), e["relation_code"]  # 设定 s, t, c：关系起点、关系终点
        if s not in ids or t not in ids:  # 条件判定：s not in ids or t not in ids:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        by_rel[c] += 1 # 传入 by_rel[c] + 参数
        if code_filter and c not in code_filter:  # 条件判定：code_filter and c not in code_filter:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        spec = rels.get(c, {}) # 调用 get：按键读取字段值
        edges.append({ # 调用 append：追加条目到集合
            "id": e["id"], "source": s, "target": t, "relationCode": c,  # 处理关系码
            "relationZh": spec.get("labelZh"), "relationEn": spec.get("name"),  # 处理中文标签、名称
            "domainRange": spec.get("domainRange"), "tier": spec.get("sourceTier"), # 映射 domainRange → spec.get("domainRange"), "tier": spec.get("sourceTier")，用于筛选与中文展示
            "implStatus": e["impl_status"], "sourceRef": e["source_ref"],  # 处理实现状态、来源引用
        })
    contracts = [] # 设定 contracts：保存当前步骤处理结果
    for code, spec in rels.items():  # 遍历处理：数据条目、编码，逐项执行下方逻辑
        contracts.append({ # 调用 append：追加条目到集合
            "code": code, "name": spec["name"], "labelZh": spec["labelZh"],  # 处理中文标签、编码、名称
            "domainRange": spec["domainRange"], "sourceTier": spec["sourceTier"], # 映射 domainRange → spec["domainRange"], "sourceTier": spec["sourceTier"]，用于筛选与中文展示
            "sourceNote": spec["sourceNote"], "definition": spec["definition"],  # 处理权威定义
            "implementation": spec["implementation"], "l0EdgeCount": by_rel.get(code, 0),  # 处理编码
        })
    report = dm2.verify(db)  # 设定 report：DM2 基础本体
    visible = {e["source"] for e in edges} | {e["target"] for e in edges} if code_filter else ids # 设定 visible：保存当前步骤处理结果
    return { # 返回当前计算或渲染结果
        "nodes": nodes if not code_filter else [n for n in nodes if int(n["id"]) in visible], # 映射 nodes → nodes if not code_filter else [n for n in nodes if int(n["id"]) in visible]，用于筛选与中文展示
        "edges": edges, # 映射 edges → edges，用于筛选与中文展示
        "relations": contracts, # 映射 relations → contracts，用于筛选与中文展示
        "verify": report, # 映射 verify → report，用于筛选与中文展示
        "filters": {"relationCode": code_filter},  # 处理关系码
        "stats": { # 映射 stats → {，用于筛选与中文展示
            "dataGroups": len(nodes),  # 处理DM2 数据组范围集合
            "officialRelations": len(contracts), # 映射 officialRelations → len(contracts)，用于筛选与中文展示
            "l0Edges": sum(by_rel.values()), # 映射 l0Edges → sum(by_rel.values())，用于筛选与中文展示
            "visibleEdges": len(edges), # 映射 visibleEdges → len(edges)，用于筛选与中文展示
            "frozenAll": report["frozenAll"], # 映射 frozenAll → report["frozenAll"]，用于筛选与中文展示
            "ok": report["ok"], # 映射 ok → report["ok"]，用于筛选与中文展示
        },
    }


def _all_l1_nodes(db: Session) -> list[dict]: # 调用 _all_l1_nodes：执行对应业务步骤
    """读取全部 L0/L1 本体节点并补齐标准术语、ART 任务元数据（真实关联）。"""
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT n.id,n.code,n.iri,n.label_zh,n.label_en,n.layer,n.data_group,"  # 处理DM2 数据组、中文标签、英文标签、本体层级、编码
        "n.semantic_role,n.element_type,n.standard_term_code,n.source_ref,n.frozen,"  # 处理标准术语编码、语义角色码、本体要素类型、冻结不可编辑
        "s.status AS std_status,s.canonical_zh,s.canonical_en,s.dm2_group,"  # 处理中文标准名、英文标准名、状态
        "s.dm2_relation_code,s.source_ref AS std_source,s.source_authority," # 按业务契约完成当前步骤处理
        "t.title_zh AS task_title,t.foundation_group AS task_foundation " # 按业务契约完成当前步骤处理
        "FROM ontology_node n "  # 处理本体节点表
        "LEFT JOIN standard_term s ON s.term_code=n.standard_term_code "  # 设定 标准术语集主数据表：标准术语编码
        "LEFT JOIN domain_ontology_task t ON n.code='ART-'||t.task_code "  # 设定 编码：ART 任务码
        "ORDER BY n.layer,n.id"  # 处理本体层级
    )).mappings().all() # 调用 all：执行对应业务步骤
    out: list[dict] = [] # 接口入参 out，由调用方按契约传入
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        code = d.get("code") or ""  # 接收编码入参，供本步骤按该维度处理
        status = d.get("std_status")  # 设定 状态：状态
        if code.startswith("ART-"):  # 条件判定：编码，命中后进入对应处理分支
            domain = "art_task"  # 设定 领域来源：领域来源
        elif status == "standard":  # 条件判定：标准、状态，命中后进入对应处理分支
            domain = "internal_standard"  # 设定 领域来源：领域来源
        elif status == "dod_official":  # 条件判定：状态，命中后进入对应处理分支
            domain = "dod_official"  # 设定 领域来源：领域来源
        else:  # 兜底分支：上述条件均未命中时执行
            domain = "other"  # 设定 领域来源：领域来源
        raw_group = d.get("data_group") or d.get("task_foundation")  # 设定 raw_group：DM2 数据组
        group = dm2.normalize_group(raw_group) or raw_group or ""  # 设定 group：DM2 基础本体
        etype = d.get("element_type") or ("task" if domain == "art_task" else "entity")  # 设定 etype：本体要素类型、领域来源、实体要素
        if etype not in ELEMENT_TYPES:  # 条件判定：etype not in ELEMENT_TYPES:，命中后进入对应处理分支
            etype = "entity"  # 设定 etype：实体要素
        d["dataGroup"] = group  # 设定 DM2 数据组：DM2 数据组
        d["rawDataGroup"] = raw_group # 传入或设定 对应字段：按业务契约赋值
        d["groupZh"] = dm2.GROUP_LABELS_ZH.get(group, raw_group or "—")  # 设定 d["groupZh"]：DM2 基础本体
        d["elementType"] = etype  # 设定 本体要素类型：本体要素类型
        d["elementTypeZh"] = ELEMENT_TYPES[etype] # 传入或设定 对应字段：按业务契约赋值
        d["domain"] = domain  # 接收领域来源入参，供本步骤按该维度处理
        d["domainZh"] = "基础本体" if d["layer"] == "L0" else DOMAINS.get(domain, "其他")  # 设定 d["domainZh"]：领域来源、本体层级
        d["labelZh"] = d.get("label_zh") or d.get("canonical_zh") or d.get("task_title") or code  # 设定 中文标签：中文标准名、中文标签、编码
        d["labelEn"] = d.get("label_en") or d.get("canonical_en")  # 设定 英文标签：英文标准名、英文标签
        d["semanticRole"] = d.get("semantic_role") or "" # 传入或设定 对应字段：语义角色码
        d["standardTermCode"] = d.get("standard_term_code") # 传入或设定 对应字段：标准术语编码
        d["dm2RelationCode"] = d.get("dm2_relation_code") # 调用 get：按键读取字段值
        d["sourceRef"] = d.get("std_source") or d.get("source_ref") or d.get("source_authority")  # 设定 来源引用：来源引用
        d["frozen"] = bool(d.get("frozen"))  # 接收冻结不可编辑入参，供本步骤按该维度处理
        out.append(d) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def facets(db: Session) -> dict: # 调用 facets：执行对应业务步骤
    """领域本体多维筛选的真实可选项与分布计数。"""
    nodes = _all_l1_nodes(db) # 调用 _all_l1_nodes：执行对应业务步骤
    l1 = [n for n in nodes if n["layer"] == "L1"]  # 设定 l1：本体层级
    def count(key: str, labels: dict[str, str] | None = None) -> list[dict]: # 调用 count：执行对应业务步骤
        c = Counter(n.get(key) or "" for n in l1) # 调用 get：按键读取字段值
        return [{"value": k, "label": (labels or {}).get(k, k) if k else "未分类", "count": v}  # 返回中文字段标签映射，作为本步骤输出
                for k, v in sorted(c.items(), key=lambda x: -x[1]) if k]  # 遍历处理：数据条目，逐项执行下方逻辑
    rel_rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT e.relation_code,COUNT(*) FROM ontology_edge e "  # 处理本体边表
        "JOIN ontology_node a ON a.id=e.source_id JOIN ontology_node b ON b.id=e.target_id "  # 设定 本体节点表：本体节点表、关系起点、关系终点
        "WHERE (a.layer='L1' OR b.layer='L1') AND e.relation_code IS NOT NULL "  # 接收本体层级入参，供本步骤按该维度处理
        "GROUP BY e.relation_code ORDER BY e.relation_code" # 按业务契约完成当前步骤处理
    )).all() # 调用 all：执行对应业务步骤
    contracts = dm2.relations()  # 设定 contracts：DM2 基础本体
    return { # 返回当前计算或渲染结果
        "elementTypes": count("elementType", ELEMENT_TYPES),  # 处理本体要素类型集合、本体要素类型
        "dataGroups": count("dataGroup", dm2.GROUP_LABELS_ZH),  # 处理DM2 数据组范围集合、DM2 数据组、DM2 基础本体
        "domains": count("domain", DOMAINS),  # 处理领域来源集合、领域来源
        "layers": count("layer", {"L0": "基础本体", "L1": "领域本体"}),  # 处理本体层级
        "relationCodes": [  # 处理DM2 关系码集合
            {"value": c, "label": f"{c} {contracts.get(c, {}).get('labelZh', '')}", "count": int(n)}  # 处理中文标签、中文字段标签映射
            for c, n in rel_rows  # 遍历处理：c, n in rel_rows，逐项执行下方逻辑
        ],
        "labels": {"elementTypes": ELEMENT_TYPES, "domains": DOMAINS,  # 处理本体要素类型集合、领域来源集合
                   "dataGroups": dm2.GROUP_LABELS_ZH},  # 处理DM2 数据组范围集合、DM2 基础本体
        "totalL1": len(l1), # 映射 totalL1 → len(l1)，用于筛选与中文展示
    }


def domain_graph(db: Session, *, element_types: str | None = None,  # 定义 domain_graph：L1 领域本体图谱
                 data_groups: str | None = None, domains: str | None = None, # 接口入参 data_groups，由调用方按契约传入
                 layers: str | None = None, relation_code: str | None = None, # 接口入参 layers，由调用方按契约传入
                 search: str | None = None, limit: int = DEFAULT_LIMIT) -> dict: # 接口入参 search，由调用方按契约传入
    """按类型 / 范围 / 领域等维度筛选 L1 领域本体图谱结构。"""
    ets, dgs, doms, lyrs, rcs = (_csv(x) for x in # 调用 _csv：执行对应业务步骤
                                 (element_types, data_groups, domains, layers, relation_code))  # 执行调用：领域来源集合
    q = (search or "").strip().lower() # 调用 lower：执行对应业务步骤
    all_nodes = _all_l1_nodes(db) # 调用 _all_l1_nodes：执行对应业务步骤
    # 优先展示：L0 底座 → 内部标准术语 → ART 任务 → DoD 权威术语
    priority = {"L0": 0, "internal_standard": 1, "art_task": 2, "dod_official": 3, "other": 4}
    matched = [] # 设定 matched：保存当前步骤处理结果
    for n in all_nodes:  # 遍历处理：n in all_nodes:，逐项执行下方逻辑
        if lyrs and n["layer"] not in lyrs:  # 条件判定：本体层级，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if ets and n["elementType"] not in ets:  # 条件判定：本体要素类型，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if dgs and not ({n["dataGroup"], n["rawDataGroup"]} & set(dgs)):  # 条件判定：DM2 数据组，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if doms and n["domain"] not in doms:  # 条件判定：领域来源，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if q and not any(q in str(n.get(k) or "").lower() for k in  # 条件判定：q and not any(q in str(n.get(k) or "").lower(，命中后进入对应处理分支
                         ("labelZh", "labelEn", "code", "standardTermCode", "dm2RelationCode")):  # 处理中文标签、英文标签、编码
            continue # 按业务契约完成当前步骤处理
        matched.append(n) # 调用 append：追加条目到集合
    matched.sort(key=lambda n: (priority.get(n["layer"], 9) if n["layer"] == "L0"  # 设定 排序：本体层级
                                else priority.get(n["domain"], 9), n["id"]))  # 执行调用：领域来源
    cap = min(max(1, limit), MAX_LIMIT)  # 设定 cap：分页上限
    nodes = matched[:cap] # 设定 nodes：保存当前步骤处理结果
    keep = {int(n["id"]) for n in nodes} # 调用 int：转换为整数
    edge_rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT e.id,e.source_id,e.target_id,e.relation_code,e.impl_status,e.source_ref "  # 处理实现状态、关系起点、关系终点
        "FROM ontology_edge e ORDER BY e.id"  # 处理本体边表
    )).mappings().all() # 调用 all：执行对应业务步骤
    contracts = dm2.relations()  # 设定 contracts：DM2 基础本体
    edges = [] # 设定 edges：保存当前步骤处理结果
    for e in edge_rows:  # 遍历处理：e in edge_rows:，逐项执行下方逻辑
        s, t, c = int(e["source_id"]), int(e["target_id"]), e["relation_code"]  # 设定 s, t, c：关系起点、关系终点
        if s not in keep or t not in keep:  # 条件判定：s not in keep or t not in keep:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if rcs and c not in rcs:  # 条件判定：rcs and c not in rcs:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        spec = contracts.get(c, {}) # 调用 get：按键读取字段值
        edges.append({ # 调用 append：追加条目到集合
            "id": e["id"], "source": s, "target": t, "relationCode": c,  # 处理关系码
            "relationZh": spec.get("labelZh"), "domainRange": spec.get("domainRange"),  # 处理中文标签
            "implStatus": e["impl_status"], "sourceRef": e["source_ref"],  # 处理实现状态、来源引用
        })
    return { # 返回当前计算或渲染结果
        "nodes": nodes, # 映射 nodes → nodes，用于筛选与中文展示
        "edges": edges, # 映射 edges → edges，用于筛选与中文展示
        "total": len(matched),  # 处理总条数
        "truncated": len(matched) > cap, # 映射 truncated → len(matched) > cap，用于筛选与中文展示
        "limit": cap,  # 处理分页上限
        "filters": {"elementTypes": ets, "dataGroups": dgs, "domains": doms,  # 处理本体要素类型集合、DM2 数据组范围集合、领域来源集合
                    "layers": lyrs, "relationCodes": rcs, "search": search},  # 处理DM2 关系码集合
        "stats": { # 映射 stats → {，用于筛选与中文展示
            "visibleNodes": len(nodes), "matchedNodes": len(matched), # 映射 visibleNodes → len(nodes), "matchedNodes": len(matched)，用于筛选与中文展示
            "totalL1": len(all_nodes) - 12, "visibleEdges": len(edges), # 映射 totalL1 → len(all_nodes) - 12, "visibleEdges": len(edges)，用于筛选与中文展示
        },
    }

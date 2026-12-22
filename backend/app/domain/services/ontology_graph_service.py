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
from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.domain.services import dm2_foundation_service as dm2

ELEMENT_TYPES = {
    "entity": "实体", "relation": "关系", "rule": "规则",
    "axiom": "公理", "function": "函数", "action": "动作", "task": "任务",
}
DOMAINS = {
    "internal_standard": "内部标准术语集（中英双语）",
    "dod_official": "DoD JP 1-02 权威术语",
    "art_task": "ADRP 1-03 任务域（ART）",
    "other": "其他沉淀本体",
}
DEFAULT_LIMIT = 180
MAX_LIMIT = 800


def _csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [x.strip() for x in value.split(",") if x.strip()]


def _l0_rows(db: Session) -> list[dict]:
    rows = db.execute(text(
        "SELECT id,code,iri,label_zh,label_en,data_group,frozen,source_ref "
        "FROM ontology_node WHERE layer='L0' ORDER BY id"
    )).mappings().all()
    out = []
    for r in rows:
        d = dict(r)
        d["labelZh"] = d.get("label_zh") or d.get("data_group")
        d["labelEn"] = d.get("label_en") or d.get("data_group")
        d["groupZh"] = dm2.GROUP_LABELS_ZH.get(d.get("data_group"), d.get("label_zh"))
        d["layer"] = "L0"
        d["elementType"] = "entity"
        d["domain"] = "foundation"
        out.append(d)
    return out


def foundation_graph(db: Session, *, relation_code: str | None = None) -> dict:
    """L0 基础本体图谱结构：12 数据组 + R01~R37 契约 + 真实骨架边 + 严格校验。"""
    nodes = _l0_rows(db)
    ids = {int(n["id"]) for n in nodes}
    rels = dm2.relations()
    code_filter = _csv(relation_code)
    edge_rows = db.execute(text(
        "SELECT e.id,e.source_id,e.target_id,e.relation_code,e.impl_status,e.source_ref "
        "FROM ontology_edge e JOIN ontology_node a ON a.id=e.source_id "
        "JOIN ontology_node b ON b.id=e.target_id "
        "WHERE a.layer='L0' AND b.layer='L0' ORDER BY e.relation_code,e.id"
    )).mappings().all()
    edges = []
    by_rel: Counter = Counter()
    for e in edge_rows:
        s, t, c = int(e["source_id"]), int(e["target_id"]), e["relation_code"]
        if s not in ids or t not in ids:
            continue
        by_rel[c] += 1
        if code_filter and c not in code_filter:
            continue
        spec = rels.get(c, {})
        edges.append({
            "id": e["id"], "source": s, "target": t, "relationCode": c,
            "relationZh": spec.get("labelZh"), "relationEn": spec.get("name"),
            "domainRange": spec.get("domainRange"), "tier": spec.get("sourceTier"),
            "implStatus": e["impl_status"], "sourceRef": e["source_ref"],
        })
    contracts = []
    for code, spec in rels.items():
        contracts.append({
            "code": code, "name": spec["name"], "labelZh": spec["labelZh"],
            "domainRange": spec["domainRange"], "sourceTier": spec["sourceTier"],
            "sourceNote": spec["sourceNote"], "definition": spec["definition"],
            "implementation": spec["implementation"], "l0EdgeCount": by_rel.get(code, 0),
        })
    report = dm2.verify(db)
    visible = {e["source"] for e in edges} | {e["target"] for e in edges} if code_filter else ids
    return {
        "nodes": nodes if not code_filter else [n for n in nodes if int(n["id"]) in visible],
        "edges": edges,
        "relations": contracts,
        "verify": report,
        "filters": {"relationCode": code_filter},
        "stats": {
            "dataGroups": len(nodes),
            "officialRelations": len(contracts),
            "l0Edges": sum(by_rel.values()),
            "visibleEdges": len(edges),
            "frozenAll": report["frozenAll"],
            "ok": report["ok"],
        },
    }


def _all_l1_nodes(db: Session) -> list[dict]:
    """读取全部 L0/L1 本体节点并补齐标准术语、ART 任务元数据（真实关联）。"""
    rows = db.execute(text(
        "SELECT n.id,n.code,n.iri,n.label_zh,n.label_en,n.layer,n.data_group,"
        "n.semantic_role,n.element_type,n.standard_term_code,n.source_ref,n.frozen,"
        "s.status AS std_status,s.canonical_zh,s.canonical_en,s.dm2_group,"
        "s.dm2_relation_code,s.source_ref AS std_source,s.source_authority,"
        "t.title_zh AS task_title,t.foundation_group AS task_foundation "
        "FROM ontology_node n "
        "LEFT JOIN standard_term s ON s.term_code=n.standard_term_code "
        "LEFT JOIN domain_ontology_task t ON n.code='ART-'||t.task_code "
        "ORDER BY n.layer,n.id"
    )).mappings().all()
    out: list[dict] = []
    for r in rows:
        d = dict(r)
        code = d.get("code") or ""
        status = d.get("std_status")
        if code.startswith("ART-"):
            domain = "art_task"
        elif status == "standard":
            domain = "internal_standard"
        elif status == "dod_official":
            domain = "dod_official"
        else:
            domain = "other"
        raw_group = d.get("data_group") or d.get("task_foundation")
        group = dm2.normalize_group(raw_group) or raw_group or ""
        etype = d.get("element_type") or ("task" if domain == "art_task" else "entity")
        if etype not in ELEMENT_TYPES:
            etype = "entity"
        d["dataGroup"] = group
        d["rawDataGroup"] = raw_group
        d["groupZh"] = dm2.GROUP_LABELS_ZH.get(group, raw_group or "—")
        d["elementType"] = etype
        d["elementTypeZh"] = ELEMENT_TYPES[etype]
        d["domain"] = domain
        d["domainZh"] = "基础本体" if d["layer"] == "L0" else DOMAINS.get(domain, "其他")
        d["labelZh"] = d.get("label_zh") or d.get("canonical_zh") or d.get("task_title") or code
        d["labelEn"] = d.get("label_en") or d.get("canonical_en")
        d["semanticRole"] = d.get("semantic_role") or ""
        d["standardTermCode"] = d.get("standard_term_code")
        d["dm2RelationCode"] = d.get("dm2_relation_code")
        d["sourceRef"] = d.get("std_source") or d.get("source_ref") or d.get("source_authority")
        d["frozen"] = bool(d.get("frozen"))
        out.append(d)
    return out


def facets(db: Session) -> dict:
    """领域本体多维筛选的真实可选项与分布计数。"""
    nodes = _all_l1_nodes(db)
    l1 = [n for n in nodes if n["layer"] == "L1"]
    def count(key: str, labels: dict[str, str] | None = None) -> list[dict]:
        c = Counter(n.get(key) or "" for n in l1)
        return [{"value": k, "label": (labels or {}).get(k, k) if k else "未分类", "count": v}
                for k, v in sorted(c.items(), key=lambda x: -x[1]) if k]
    rel_rows = db.execute(text(
        "SELECT e.relation_code,COUNT(*) FROM ontology_edge e "
        "JOIN ontology_node a ON a.id=e.source_id JOIN ontology_node b ON b.id=e.target_id "
        "WHERE (a.layer='L1' OR b.layer='L1') AND e.relation_code IS NOT NULL "
        "GROUP BY e.relation_code ORDER BY e.relation_code"
    )).all()
    contracts = dm2.relations()
    return {
        "elementTypes": count("elementType", ELEMENT_TYPES),
        "dataGroups": count("dataGroup", dm2.GROUP_LABELS_ZH),
        "domains": count("domain", DOMAINS),
        "layers": count("layer", {"L0": "基础本体", "L1": "领域本体"}),
        "relationCodes": [
            {"value": c, "label": f"{c} {contracts.get(c, {}).get('labelZh', '')}", "count": int(n)}
            for c, n in rel_rows
        ],
        "labels": {"elementTypes": ELEMENT_TYPES, "domains": DOMAINS,
                   "dataGroups": dm2.GROUP_LABELS_ZH},
        "totalL1": len(l1),
    }


def domain_graph(db: Session, *, element_types: str | None = None,
                 data_groups: str | None = None, domains: str | None = None,
                 layers: str | None = None, relation_code: str | None = None,
                 search: str | None = None, limit: int = DEFAULT_LIMIT) -> dict:
    """按类型 / 范围 / 领域等维度筛选 L1 领域本体图谱结构。"""
    ets, dgs, doms, lyrs, rcs = (_csv(x) for x in
                                 (element_types, data_groups, domains, layers, relation_code))
    q = (search or "").strip().lower()
    all_nodes = _all_l1_nodes(db)
    # 优先展示：L0 底座 → 内部标准术语 → ART 任务 → DoD 权威术语
    priority = {"L0": 0, "internal_standard": 1, "art_task": 2, "dod_official": 3, "other": 4}
    matched = []
    for n in all_nodes:
        if lyrs and n["layer"] not in lyrs:
            continue
        if ets and n["elementType"] not in ets:
            continue
        if dgs and not ({n["dataGroup"], n["rawDataGroup"]} & set(dgs)):
            continue
        if doms and n["domain"] not in doms:
            continue
        if q and not any(q in str(n.get(k) or "").lower() for k in
                         ("labelZh", "labelEn", "code", "standardTermCode", "dm2RelationCode")):
            continue
        matched.append(n)
    matched.sort(key=lambda n: (priority.get(n["layer"], 9) if n["layer"] == "L0"
                                else priority.get(n["domain"], 9), n["id"]))
    cap = min(max(1, limit), MAX_LIMIT)
    nodes = matched[:cap]
    keep = {int(n["id"]) for n in nodes}
    edge_rows = db.execute(text(
        "SELECT e.id,e.source_id,e.target_id,e.relation_code,e.impl_status,e.source_ref "
        "FROM ontology_edge e ORDER BY e.id"
    )).mappings().all()
    contracts = dm2.relations()
    edges = []
    for e in edge_rows:
        s, t, c = int(e["source_id"]), int(e["target_id"]), e["relation_code"]
        if s not in keep or t not in keep:
            continue
        if rcs and c not in rcs:
            continue
        spec = contracts.get(c, {})
        edges.append({
            "id": e["id"], "source": s, "target": t, "relationCode": c,
            "relationZh": spec.get("labelZh"), "domainRange": spec.get("domainRange"),
            "implStatus": e["impl_status"], "sourceRef": e["source_ref"],
        })
    return {
        "nodes": nodes,
        "edges": edges,
        "total": len(matched),
        "truncated": len(matched) > cap,
        "limit": cap,
        "filters": {"elementTypes": ets, "dataGroups": dgs, "domains": doms,
                    "layers": lyrs, "relationCodes": rcs, "search": search},
        "stats": {
            "visibleNodes": len(nodes), "matchedNodes": len(matched),
            "totalL1": len(all_nodes) - 12, "visibleEdges": len(edges),
        },
    }

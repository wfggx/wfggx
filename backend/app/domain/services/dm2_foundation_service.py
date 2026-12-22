"""DM2 基础本体严格核实与加固服务（12 数据组 + 37 关系）。

基础本体是领域本体挂载的唯一底座，必须与 foundation_relations_37.json 逐条一致：
- L0 恰好 12 个节点，严格对应 DM2 官方 12 数据组（冻结、不可编辑）；
- relation_contract 官方契约恰好 R01~R37 共 37 条，逐条带来源层级；
- L0 骨架边按 37 条契约的域值生成，A 类 OWL 原生构念单独标注；
- 旧 12 类命名（Activity/Organization/...）作为兼容别名平移到 DM2 12 组，
  避免历史实例、视图、图谱投影出现孤岛。
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

_DATA_DIR = Path(__file__).resolve().parents[3] / "data"
_CONTRACT_FILE = _DATA_DIR / "foundation_relations_37.json"

# DM2 12 数据组规范中文名
GROUP_LABELS_ZH: dict[str, str] = {
    "Goals": "目标",
    "Capability": "能力",
    "Activities": "活动",
    "Performer": "执行者",
    "Services": "服务",
    "ResourceFlows": "资源流",
    "InformationAndData": "信息与数据",
    "Project": "项目",
    "TrainingSkillEducation": "训练技能教育",
    "Rules": "规则",
    "Measures": "度量",
    "Locations": "位置",
}

# 兼容别名：旧系统 12 类 / 契约域值词 -> DM2 12 数据组
GROUP_ALIAS: dict[str, str] = {
    "Goals": "Goals", "Goal": "Goals", "Objective": "Goals", "Objectives": "Goals",
    "DesiredEffect": "Goals", "Effect": "Goals", "Responsibility": "Goals",
    "Capability": "Capability", "Capabilities": "Capability",
    "Activities": "Activities", "Activity": "Activities", "Action": "Activities",
    "Task": "Activities", "ART Task": "Activities",
    "Performer": "Performer", "Organization": "Performer", "Person": "Performer",
    "Commander": "Performer", "Force": "Performer",
    "Services": "Services", "Service": "Services",
    "ResourceFlows": "ResourceFlows", "ResourceFlow": "ResourceFlows",
    "Resource": "ResourceFlows", "System": "ResourceFlows",
    "InformationAndData": "InformationAndData", "Information": "InformationAndData",
    "Data": "InformationAndData", "Event": "InformationAndData",
    "Evidence": "InformationAndData", "Pedigree": "InformationAndData",
    "Tuple": "InformationAndData", "Term": "InformationAndData",
    "Assertion": "InformationAndData", "AuthoritySource": "InformationAndData",
    "BusinessClass": "InformationAndData", "NewVersion": "InformationAndData",
    "OldVersion": "InformationAndData", "DataGroup": "InformationAndData",
    "Project": "Project",
    "TrainingSkillEducation": "TrainingSkillEducation", "Training": "TrainingSkillEducation",
    "Skill": "TrainingSkillEducation", "Education": "TrainingSkillEducation",
    "Rules": "Rules", "Rule": "Rules", "Condition": "Rules",
    "Measures": "Measures", "Measure": "Measures",
    "Locations": "Locations", "Location": "Locations",
    "Thing": "*", "Individual": "*", "Type": "*", "Any": "*", "任何要素": "*",
}


def normalize_group(raw: str | None) -> str | None:
    """把任意历史/契约数据组名归一到 DM2 12 组；'*' 表示任意组。"""
    if not raw:
        return None
    return GROUP_ALIAS.get(str(raw).strip(), None)


@lru_cache(maxsize=1)
def contract() -> dict:
    return json.loads(_CONTRACT_FILE.read_text(encoding="utf-8"))


def groups() -> list[str]:
    return list(contract()["dataGroups"])


@lru_cache(maxsize=1)
def relations() -> dict[str, dict[str, Any]]:
    """R01~R37 -> 结构化契约。"""
    out: dict[str, dict[str, Any]] = {}
    for rec in contract()["records"]:
        dr = rec["domainRange"]
        if "→" in dr:
            left, _, right = dr.partition("→")
        elif "↔" in dr:
            left, _, right = dr.partition("↔")
        else:
            left = right = ""
        out[rec["relationId"]] = {
            "code": rec["relationId"],
            "name": rec["name"],
            "labelZh": rec["labelZh"],
            "domainRange": dr,
            "domainGroups": _parse_side(left),
            "rangeGroups": _parse_side(right),
            "sourceTier": rec["sourceTier"],
            "sourceNote": rec["sourceNote"],
            "definition": rec["definition"],
            "implementation": rec["implementation"],
        }
    return out


def _parse_side(raw: str) -> list[str]:
    out: list[str] = []
    for tok in re.split(r"[/、,，]+", raw or ""):
        g = normalize_group(tok.strip())
        if g and g not in out:
            out.append(g)
    return out


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_l0(db: Session) -> dict[str, int]:
    """将 L0 严格校准为 DM2 12 数据组（复用 id 1..12，避免外键断裂）。"""
    now = _now()
    gs = groups()
    existing = {r[1]: int(r[0]) for r in db.execute(
        text("SELECT id,data_group FROM ontology_node WHERE layer='L0'")
    ).all()}
    ordered_ids = [int(r[0]) for r in db.execute(
        text("SELECT id FROM ontology_node WHERE layer='L0' ORDER BY id")
    ).all()]
    out: dict[str, int] = {}
    for idx, g in enumerate(gs):
        code = f"DM2-G{idx+1:02d}"
        iri = f"dm2:{g}"
        if g in existing:
            nid = existing[g]
            db.execute(text(
                "UPDATE ontology_node SET code=:c,iri=:i,label_zh=:z,label_en=:e,"
                "data_group=:g,layer='L0',frozen=1,source_ref=:sr,updated_at=:u WHERE id=:id"
            ), {"c": code, "i": iri, "z": GROUP_LABELS_ZH[g], "e": g, "g": g,
                "sr": "DoDAF v2.02 Vol.II DM2 12 Data Groups", "u": now, "id": nid})
        elif idx < len(ordered_ids):
            nid = ordered_ids[idx]
            db.execute(text(
                "UPDATE ontology_node SET code=:c,iri=:i,label_zh=:z,label_en=:e,"
                "data_group=:g,layer='L0',frozen=1,source_ref=:sr,updated_at=:u WHERE id=:id"
            ), {"c": code, "i": iri, "z": GROUP_LABELS_ZH[g], "e": g, "g": g,
                "sr": "DoDAF v2.02 Vol.II DM2 12 Data Groups", "u": now, "id": nid})
        else:
            r = db.execute(text(
                "INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"
                "frozen,source_ref,created_at) VALUES(:c,:i,:z,:e,'L0',:g,1,:sr,:ca)"
            ), {"c": code, "i": iri, "z": GROUP_LABELS_ZH[g], "e": g, "g": g,
                "sr": "DoDAF v2.02 Vol.II DM2 12 Data Groups", "ca": now})
            nid = int(r.lastrowid)
        out[g] = nid
    # 删除多余的 L0 节点（正常不会发生）
    for g, nid in existing.items():
        if g not in gs and nid not in out.values():
            db.execute(text("DELETE FROM ontology_edge WHERE source_id=:n OR target_id=:n"), {"n": nid})
            db.execute(text("DELETE FROM ontology_node WHERE id=:n"), {"n": nid})
    return out


def _ensure_contract(db: Session) -> int:
    """把 relation_contract 严格校准为 R01~R37 官方契约。"""
    now = _now()
    rels = relations()
    existing = {r[0]: int(r[1]) for r in db.execute(
        text("SELECT code,id FROM relation_contract")
    ).all()}
    for code, spec in rels.items():
        impl = "implemented" if (spec["sourceTier"] == "B_datasemantic"
                                 or code in ("R01", "R02", "R06", "R07")) else "contract_only"
        if code in existing:
            cid = existing[code]
            db.execute(text(
                "UPDATE relation_contract SET name_zh=:z,name_en=:e,category=:cat,"
                "is_official_dm2=1,impl_status=:st,domain_group=:dg,range_group=:rg,"
                "definition=:df,source_ref=:sr,version='1.0',updated_at=:u WHERE id=:id"
            ), {"z": spec["labelZh"], "e": spec["name"], "cat": spec["sourceTier"],
                "st": impl, "dg": spec["domainRange"], "rg": None,
                "df": spec["definition"], "sr": spec["sourceNote"], "u": now, "id": cid})
        else:
            db.execute(text(
                "INSERT INTO relation_contract(code,name_zh,name_en,category,is_official_dm2,"
                "impl_status,domain_group,definition,source_ref,version,created_at,updated_at) "
                "VALUES(:c,:z,:e,:cat,1,:st,:dg,:df,:sr,'1.0',:ca,:ua)"
            ), {"c": code, "z": spec["labelZh"], "e": spec["name"], "cat": spec["sourceTier"],
                "st": impl, "dg": spec["domainRange"], "df": spec["definition"],
                "sr": spec["sourceNote"], "ca": now, "ua": now})
    return len(rels)


def _ensure_l0_edges(db: Session, l0: dict[str, int]) -> int:
    """按 37 条契约逐条落 L0 骨架边；任意组('*')以代表组落边。"""
    now = _now()
    reps = ["Activities", "Performer", "ResourceFlows", "InformationAndData", "Goals", "Rules"]
    added = 0
    for code, spec in relations().items():
        all_wild = "*" in spec["domainGroups"] and "*" in spec["rangeGroups"]
        doms = [g for g in spec["domainGroups"] if g in l0]
        rngs = [g for g in spec["rangeGroups"] if g in l0]
        if all_wild:
            # 通用构念（Thing/Any）：只在代表组上落自环，避免 30 条交叉边污染图谱
            doms = rngs = [g for g in reps if g in l0]
        elif "*" in spec["domainGroups"]:
            doms = [g for g in reps if g in l0]
        elif "*" in spec["rangeGroups"]:
            rngs = [g for g in reps if g in l0]
        if not doms or not rngs:
            continue
        for dg in doms:
            for rg in rngs:
                s, t = l0[dg], l0[rg]
                if s == t and not (all_wild or dg == rg):
                    continue
                cur = db.execute(text(
                    "SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t "
                    "AND relation_code=:c"
                ), {"s": s, "t": t, "c": code}).first()
                if cur:
                    continue
                db.execute(text(
                    "INSERT INTO ontology_edge(source_id,target_id,relation_code,impl_status,"
                    "source_ref,created_at) VALUES(:s,:t,:c,:st,:sr,:ca)"
                ), {"s": s, "t": t, "c": code,
                    "st": "implemented" if spec["sourceTier"] != "C_engineering" else "partial",
                    "sr": f"DM2 基础本体契约 {code} ({spec['domainRange']})", "ca": now})
                added += 1
    # 清理非 DM2 契约的 L0 边（旧版按旧 12 类映射生成的边）
    codes = list(relations().keys())
    code_literals = ",".join("'" + c + "'" for c in codes)
    db.execute(text(
        "DELETE FROM ontology_edge "
        "WHERE source_id IN (SELECT id FROM ontology_node WHERE layer='L0') "
        "AND target_id IN (SELECT id FROM ontology_node WHERE layer='L0') "
        f"AND (relation_code NOT IN ({code_literals}) OR relation_code IS NULL)"
    ))
    return added


def normalize_existing_groups(db: Session) -> int:
    """把 L1 节点、术语、实例域归属中的旧数据组名平移到 DM2 12 组。"""
    changed = 0
    for table, col in [
        ("ontology_node", "data_group"),
        ("standard_term", "dm2_group"),
        ("term", "domain"),
        ("instance_domain", "domain_group"),
    ]:
        rows = db.execute(text(f"SELECT DISTINCT {col} FROM {table} WHERE {col} IS NOT NULL")).all()
        for (val,) in rows:
            target = normalize_group(val)
            if target and target != "*" and target != val:
                db.execute(text(f"UPDATE {table} SET {col}=:t WHERE {col}=:v"),
                           {"t": target, "v": val})
                changed += 1
    return changed


def verify(db: Session) -> dict:
    """严格核实基础本体，返回可审计的校验报告。"""
    gs = groups()
    rels = relations()
    l0_rows = db.execute(text(
        "SELECT id,code,label_en,data_group,frozen FROM ontology_node WHERE layer='L0' ORDER BY id"
    )).all()
    actual_groups = [r[3] for r in l0_rows]
    l0 = {r[3]: int(r[0]) for r in l0_rows}
    contract_rows = {r[0]: r for r in db.execute(
        text("SELECT code,name_en,impl_status FROM relation_contract WHERE is_official_dm2=1")
    ).all()}
    edge_rows = db.execute(text(
        "SELECT e.relation_code,COUNT(*) FROM ontology_edge e "
        "JOIN ontology_node a ON a.id=e.source_id JOIN ontology_node b ON b.id=e.target_id "
        "WHERE a.layer='L0' AND b.layer='L0' GROUP BY e.relation_code"
    )).all()
    edge_counts = {r[0]: int(r[1]) for r in edge_rows}
    missing_groups = [g for g in gs if g not in actual_groups]
    extra_groups = [g for g in actual_groups if g not in gs]
    missing_rels = [c for c in rels if c not in contract_rows]
    extra_rels = [c for c in contract_rows if c not in rels]
    # A 类 OWL 原生承载的 R01/R06/R07 不要求 L0 边
    owl_native = {"R01", "R06", "R07"}
    uncovered_rels = [c for c in rels if c not in owl_native and edge_counts.get(c, 0) == 0]
    ok = not (missing_groups or extra_groups or missing_rels or extra_rels or uncovered_rels)
    return {
        "ok": ok,
        "dataGroups": {"expected": 12, "actual": len(actual_groups),
                       "missing": missing_groups, "extra": extra_groups, "values": actual_groups},
        "relations": {"expected": 37, "actual": len(contract_rows),
                      "missing": missing_rels, "extra": extra_rels},
        "l0Edges": {"total": sum(edge_counts.values()), "byRelation": edge_counts,
                    "uncovered": uncovered_rels, "owlNative": sorted(owl_native)},
        "frozenAll": all(bool(r[4]) for r in l0_rows),
    }


def harden(db: Session, *, normalize: bool = True) -> dict:
    """一次性加固并返回校验报告。"""
    if normalize:
        normalize_existing_groups(db)
    l0 = _ensure_l0(db)
    _ensure_contract(db)
    _ensure_l0_edges(db, l0)
    db.commit()
    report = verify(db)
    if not report["ok"]:
        raise RuntimeError(f"DM2 基础本体校验未通过: {json.dumps(report, ensure_ascii=False)}")
    return report

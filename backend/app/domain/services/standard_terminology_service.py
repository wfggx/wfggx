"""标准术语集与 DM2 领域本体构建服务（M32 根基层）。

业务闭环：
1. 内部标准术语集（中英双语 + 六类本体要素：实体/关系/规则/公理/函数/动作）
   -> standard_term / standard_term_alias；
2. 同步进 term / term_alt_label，让现有对齐、术语管理、定向抽取全部共享同一锚点；
3. 依托 DM2 基础本体（12 数据组 + R01~R37 关系契约）构建 L1 领域本体节点与
   语义边，节点不冻结，可在语义网/52 视图中查看、修订、校核后回写；
4. 为抽取链路提供统一词典索引（含中英 surface、别名、要素类型、DM2 归属与关系域值）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.domain.services import audit_service
from app.domain.services.dm2_foundation_service import GROUP_ALIAS as _DM2_GROUP_ALIAS, normalize_group
from app.domain.services.term_match import build_pattern, normalize_key

_DATA_DIR = Path(__file__).resolve().parents[3] / "data"
_CATALOG = _DATA_DIR / "standard_terminology.json"
_DM2_CONTRACT = _DATA_DIR / "foundation_relations_37.json"

ELEMENT_TYPES = {
    "entity": "实体", "relation": "关系", "rule": "规则",
    "axiom": "公理", "function": "函数", "action": "动作",
}

# DM2 契约域值词 → L0 12 数据组（唯一权威映射见 dm2_foundation_service）
_GROUP_ALIAS = {k: (v if v != "*" else "") for k, v in _DM2_GROUP_ALIAS.items()}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    if not _CATALOG.exists():
        return {"version": "0", "total": 0, "terms": []}
    return json.loads(_CATALOG.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def dm2_contract() -> dict[str, dict]:
    """R01~R37 → {name, labelZh, domainGroups, rangeGroups}。"""
    if not _DM2_CONTRACT.exists():
        return {}
    raw = json.loads(_DM2_CONTRACT.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for rec in raw.get("records", []):
        dr = rec.get("domainRange", "")
        left, _, right = dr.partition("→")
        if "→" not in dr:
            left, _, right = dr.partition("↔")
        out[rec["relationId"]] = {
            "name": rec.get("name", ""),
            "labelZh": rec.get("labelZh", ""),
            "domainRange": dr,
            "domainGroups": _parse_groups(left),
            "rangeGroups": _parse_groups(right),
        }
    return out


def _parse_groups(raw: str) -> list[str]:
    tokens = re.split(r"[/、,，]+", raw or "")
    out: list[str] = []
    for tok in tokens:
        tok = tok.strip()
        g = _GROUP_ALIAS.get(tok)
        if g and g not in out:
            out.append(g)
    return out


def _l0_groups(db: Session) -> dict[str, int]:
    return {r[0]: int(r[1]) for r in db.execute(
        text("SELECT data_group,id FROM ontology_node WHERE layer='L0' AND data_group IS NOT NULL")
    ).all()}


def _l1_by_code(db: Session) -> dict[str, int]:
    return {r[0]: int(r[1]) for r in db.execute(
        text("SELECT standard_term_code,id FROM ontology_node WHERE standard_term_code IS NOT NULL")
    ).all()}


def _upsert_standard_term(db: Session, t: dict) -> int:
    now = _now()
    row = db.execute(
        text("SELECT id FROM standard_term WHERE term_code=:c"), {"c": t["termCode"]}
    ).first()
    if row:
        tid = int(row[0])
        db.execute(
            text("UPDATE standard_term SET canonical_zh=:z,canonical_en=:e,element_type=:et,"
                 "dm2_group=:g,dm2_relation_code=:rc,semantic_role=:sr,definition_zh=:df,"
                 "source_ref=:sf,updated_at=:ua WHERE id=:id"),
            {"z": t["canonicalZh"], "e": t["canonicalEn"], "et": t["elementType"],
             "g": t.get("dm2Group"), "rc": t.get("dm2RelationCode"),
             "sr": t.get("semanticRole", "SR-01"), "df": t.get("definitionZh"),
             "sf": t.get("sourceRef"), "ua": now, "id": tid},
        )
    else:
        r = db.execute(
            text("INSERT INTO standard_term(term_code,canonical_zh,canonical_en,element_type,"
                 "dm2_group,dm2_relation_code,semantic_role,definition_zh,source_ref,status,"
                 "classification,created_at,updated_at) "
                 "VALUES(:c,:z,:e,:et,:g,:rc,:sr,:df,:sf,'standard',0,:ca,:ua)"),
            {"c": t["termCode"], "z": t["canonicalZh"], "e": t["canonicalEn"],
             "et": t["elementType"], "g": t.get("dm2Group"),
             "rc": t.get("dm2RelationCode"), "sr": t.get("semanticRole", "SR-01"),
             "df": t.get("definitionZh"), "sf": t.get("sourceRef"), "ca": now, "ua": now},
        )
        tid = int(r.lastrowid)
    db.execute(text("DELETE FROM standard_term_alias WHERE term_id=:t"), {"t": tid})
    for a in t.get("aliases", []):
        db.execute(
            text("INSERT OR IGNORE INTO standard_term_alias(term_id,alias,language,alias_type) "
                 "VALUES(:t,:a,:l,:at)"),
            {"t": tid, "a": a["label"], "l": a.get("language", "zh"),
             "at": a.get("alias_type", "synonym")},
        )
    return tid


def _sync_term_and_ontology(db: Session, *, t: dict,
                            l0: dict[str, int], user_id: int) -> int | None:
    """同步标准术语到 term 与 L1 领域本体节点，并绑定 DM2 关系骨架。"""
    now = _now()
    group = t.get("dm2Group")
    # 1) term 表（中文主名 + 英文别名 + 标准术语码 + 六类要素）
    row = db.execute(
        text("SELECT id FROM term WHERE canonical=:z AND deleted_at IS NULL LIMIT 1"),
        {"z": t["canonicalZh"]},
    ).first()
    if row:
        tid = int(row[0])
        db.execute(
            text("UPDATE term SET label_en=:e,definition=:df,domain=:g,workflow_status='confirmed',"
                 "source='seed',element_type=:et,standard_term_code=:sc,dm2_relation_code=:rc,"
                 "updated_at=:ua WHERE id=:id"),
            {"e": t["canonicalEn"], "df": t.get("definitionZh"), "g": group,
             "et": t["elementType"], "sc": t["termCode"], "rc": t.get("dm2RelationCode"),
             "ua": now, "id": tid},
        )
    else:
        r = db.execute(
            text("INSERT INTO term(source,canonical,language,label_en,workflow_status,definition,"
                 "domain,classification,created_at,updated_at,element_type,standard_term_code,"
                 "dm2_relation_code) VALUES('seed',:z,'zh',:e,'confirmed',:df,:g,0,:ca,:ua,:et,:sc,:rc)"),
            {"z": t["canonicalZh"], "e": t["canonicalEn"], "df": t.get("definitionZh"),
             "g": group, "ca": now, "ua": now, "et": t["elementType"],
             "sc": t["termCode"], "rc": t.get("dm2RelationCode")},
        )
        tid = int(r.lastrowid)
    for a in t.get("aliases", []):
        db.execute(
            text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "
                 "VALUES(:t,:l,:lt,:lg)"),
            {"t": tid, "l": a["label"], "lt": a.get("alias_type", "synonym"),
             "lg": a.get("language", "zh")},
        )
    # 英文标准名也入 term_alt_label，保证对齐/搜索能反查
    db.execute(
        text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "
             "VALUES(:t,:l,'synonym','en')"),
        {"t": tid, "l": t["canonicalEn"]},
    )

    # 2) L1 领域本体节点（不冻结，允许语义网/视图修订后再校核入库）
    iri = f"kg:std:{t['termCode']}"
    row = db.execute(text("SELECT id FROM ontology_node WHERE iri=:i"), {"i": iri}).first()
    if row:
        nid = int(row[0])
        db.execute(
            text("UPDATE ontology_node SET label_zh=:z,label_en=:e,data_group=:g,"
                 "semantic_role=:sr,definition=:df,source_ref=:sf,element_type=:et,"
                 "standard_term_code=:sc WHERE id=:id"),
            {"z": t["canonicalZh"], "e": t["canonicalEn"], "g": group,
             "sr": t.get("semanticRole", "SR-01"), "df": t.get("definitionZh"),
             "sf": t.get("sourceRef"), "et": t["elementType"],
             "sc": t["termCode"], "id": nid},
        )
    else:
        r = db.execute(
            text("INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"
                 "semantic_role,definition,source_ref,frozen,created_at,element_type,"
                 "standard_term_code) VALUES(:c,:i,:z,:e,'L1',:g,:sr,:df,:sf,0,:ca,:et,:sc)"),
            {"c": t["termCode"], "i": iri, "z": t["canonicalZh"], "e": t["canonicalEn"],
             "g": group, "sr": t.get("semanticRole", "SR-01"),
             "df": t.get("definitionZh"), "sf": t.get("sourceRef"), "ca": now,
             "et": t["elementType"], "sc": t["termCode"]},
        )
        nid = int(r.lastrowid)
    db.execute(
        text("INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,"
             "created_by,created_at) VALUES(:t,:n,'realizes',:u,:ca)"),
        {"t": tid, "n": nid, "u": user_id, "ca": now},
    )
    # 3) L1 -> L0 DM2 类型继承边（R02 superSubtype）
    contract = dm2_contract()
    target_group = group
    if not target_group and t.get("dm2RelationCode"):
        rc = contract.get(t["dm2RelationCode"], {})
        gs = rc.get("domainGroups") or []
        target_group = gs[0] if gs else None
    l0_id = l0.get(target_group or "")
    if l0_id and l0_id != nid:
        db.execute(
            text("INSERT OR IGNORE INTO ontology_edge(source_id,target_id,relation_code,"
                 "impl_status,source_ref,created_at) VALUES(:s,:t,'R02','implemented',:sr,:ca)"),
            {"s": nid, "t": l0_id, "sr": "DM2 基础本体 + 内部标准术语集", "ca": now},
        )
    return nid


def _ensure_dm2_skeleton(db: Session, *, l0: dict[str, int], l1: dict[str, int]) -> int:
    """按 DM2 R01~R37 域值契约补 L0 骨架边与 L1 代表节点关系边。"""
    now = _now()
    added = 0
    for code, spec in dm2_contract().items():
        doms, ranges = spec["domainGroups"], spec["rangeGroups"]
        if not doms or not ranges:
            continue
        # L0 骨架边
        for dg in doms:
            for rg in ranges:
                s, t = l0.get(dg), l0.get(rg)
                if not s or not t or s == t:
                    continue
                cur = db.execute(
                    text("SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t "
                         "AND relation_code=:c"), {"s": s, "t": t, "c": code}
                ).first()
                if cur:
                    continue
                db.execute(
                    text("INSERT INTO ontology_edge(source_id,target_id,relation_code,"
                         "impl_status,source_ref,created_at) VALUES(:s,:t,:c,'implemented',:sr,:ca)"),
                    {"s": s, "t": t, "c": code, "sr": "DM2 基础本体关系契约", "ca": now},
                )
                added += 1
        # L1 代表节点关系边：该关系术语节点 -> 值域代表术语节点
        rel_node = l1.get(f"STD-REL-{int(code[1:]):04d}")
        for rg in ranges:
            rep = db.execute(
                text("SELECT id FROM ontology_node WHERE layer='L1' AND data_group=:g "
                     "ORDER BY id LIMIT 1"), {"g": rg}
            ).first()
            if not rel_node or not rep or int(rep[0]) == rel_node:
                continue
            cur = db.execute(
                text("SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t "
                     "AND relation_code=:c"), {"s": rel_node, "t": int(rep[0]), "c": code}
            ).first()
            if cur:
                continue
            db.execute(
                text("INSERT INTO ontology_edge(source_id,target_id,relation_code,"
                     "impl_status,source_ref,created_at) VALUES(:s,:t,:c,'implemented',:sr,:ca)"),
                {"s": rel_node, "t": int(rep[0]), "c": code,
                 "sr": "DM2 关系骨架 + 标准术语集", "ca": now},
            )
            added += 1
    return added


def ensure_built(db: Session, *, user_id: int = 1, user_name: str = "system") -> dict:
    """幂等自举标准术语集与 DM2 领域本体。"""
    catalog = load_catalog()
    terms = catalog.get("terms", [])
    if not terms:
        return {"standardTerms": 0, "addedEdges": 0, "rebuilt": False}
    existing = int(db.execute(text("SELECT COUNT(*) FROM standard_term")).scalar_one())
    for t in terms:
        _upsert_standard_term(db, t)
    l0 = _l0_groups(db)
    for t in terms:
        _sync_term_and_ontology(db, t=t, l0=l0, user_id=user_id)
    l1 = _l1_by_code(db)
    added_edges = _ensure_dm2_skeleton(db, l0=l0, l1=l1)
    db.commit()
    if existing != len(terms) or added_edges:
        audit_service.record(
            db, user_id, user_name, "standard_terminology_ensure", "standard_term",
            after={"standardTerms": len(terms), "addedEdges": added_edges,
                   "firstBootstrap": existing == 0},
        )
        db.commit()
    return {"standardTerms": len(terms), "addedEdges": added_edges,
            "rebuilt": existing != len(terms)}


def extraction_index(db: Session, *, scope: dict | None = None) -> dict[str, Any]:
    """装配抽取锚点索引：中英 surface + 别名 + 六类要素 + DM2 归属 + 关系域值。

    返回结构供 rule_extractor 与 capabilities_service 共用，确保抽取与本体
    使用同一套标准术语，不再各查各的字典。scope 可限定领域本体范围
    （elementTypes / dataGroups / domains），使抽取严格依据所选 L1 本体。
    """
    scope = scope or {}
    ets = set(scope.get("elementTypes") or [])
    dgs = set(scope.get("dataGroups") or [])
    doms = set(scope.get("domains") or [])
    rows = db.execute(text(
        "SELECT term_code,canonical_zh,canonical_en,element_type,dm2_group,"
        "dm2_relation_code,semantic_role,status FROM standard_term "
        "WHERE status IN ('standard','dod_official')"
    )).mappings().all()
    l1 = _l1_by_code(db)
    alias_rows = db.execute(text(
        "SELECT s.term_code,a.alias,a.language,a.alias_type FROM standard_term_alias a "
        "JOIN standard_term s ON s.id=a.term_id WHERE s.status IN ('standard','dod_official')"
    )).all()
    aliases: dict[str, list[tuple[str, str, str]]] = {}
    for code, alias, lang, atype in alias_rows:
        aliases.setdefault(code, []).append((alias, lang, atype))

    surfaces: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for r in rows:
        code, zh, en = r["term_code"], r["canonical_zh"], r["canonical_en"]
        nid = l1.get(code)
        # 归一到 L0 数据组名，保证与 DM2 关系契约的域值集合一致
        group = _GROUP_ALIAS.get(r["dm2_group"] or "", r["dm2_group"])
        if ets and r["element_type"] not in ets:
            continue
        if dgs and group not in dgs:
            continue
        if doms and ("internal_standard" if r["status"] == "standard" else "dod_official") not in doms:
            continue
        for surface, lang, weight in [(zh, "zh", 0.95), (en, "en", 0.92)]:
            key = (normalize_key(surface), code)
            if key in seen:
                continue
            seen.add(key)
            surfaces.append({
                "surface": surface, "canonical": zh, "labelEn": en,
                "termCode": code, "elementType": r["element_type"],
                "dm2Group": group, "dm2RelationCode": r["dm2_relation_code"],
                "semanticRole": r["semantic_role"], "nodeId": nid,
                "language": lang, "confidence": weight, "aliasType": "canonical",
            })
        for alias, lang, atype in aliases.get(code, []):
            key = (normalize_key(alias), code)
            if key in seen:
                continue
            seen.add(key)
            surfaces.append({
                "surface": alias, "canonical": zh, "labelEn": en,
                "termCode": code, "elementType": r["element_type"],
                "dm2Group": group, "dm2RelationCode": r["dm2_relation_code"],
                "semanticRole": r["semantic_role"], "nodeId": nid,
                "language": lang or "zh",
                "confidence": 0.86 if atype == "abbr" else 0.80,
                "aliasType": atype,
            })
    # DoD 权威缩写词典（无对应正式术语词条的缩写独立词）同样作为抽取锚点
    abbrev_rows = db.execute(text(
        "SELECT standard_term_code,canonical,definition FROM term "
        "WHERE standard_term_code LIKE 'DOD-AB-%' AND deleted_at IS NULL"
    )).all()
    for code, abbr, dfn in abbrev_rows:
        if (ets and "entity" not in ets) or (dgs and "InformationAndData" not in dgs) \
                or (doms and "dod_official" not in doms):
            continue
        key = (normalize_key(abbr), code)
        if key in seen:
            continue
        seen.add(key)
        surfaces.append({
            "surface": abbr, "canonical": abbr, "labelEn": dfn or abbr,
            "termCode": code, "elementType": "entity",
            "dm2Group": "InformationAndData", "dm2RelationCode": None,
            "semanticRole": "SR-01", "nodeId": None,
            "language": "en", "confidence": 0.84, "aliasType": "abbr",
        })
    # 按 surface 长度降序，优先长术语（避免 "fire" 抢占 "fire support"）
    surfaces.sort(key=lambda x: -len(x["surface"]))
    compiled = []
    used_codes: set[str] = set()
    for s in surfaces:
        pat = build_pattern(s["surface"])
        if pat:
            compiled.append({**s, "pattern": pat})
            if s.get("nodeId"):
                used_codes.add(s["termCode"])
    return {
        "surfaces": compiled,
        "relations": dm2_contract(),
        "l0Groups": _l0_groups(db),
        "l1ByCode": {k: v for k, v in l1.items() if k in used_codes} if scope else l1,
        "anchorCount": len(compiled),
        "scope": scope,
    }


def stats(db: Session) -> dict:
    by_type = {r[0]: int(r[1]) for r in db.execute(
        text("SELECT element_type,COUNT(*) FROM standard_term GROUP BY element_type")
    ).all()}
    aliases = int(db.execute(text("SELECT COUNT(*) FROM standard_term_alias")).scalar_one())
    linked = int(db.execute(
        text("SELECT COUNT(*) FROM term t JOIN term_ontology_link l ON l.term_id=t.id "
             "WHERE t.standard_term_code IS NOT NULL")
    ).scalar_one())
    by_status = {r[0]: int(r[1]) for r in db.execute(
        text("SELECT status,COUNT(*) FROM standard_term GROUP BY status")
    ).all()}
    running_terms = int(db.execute(
        text("SELECT COUNT(*) FROM term WHERE deleted_at IS NULL")
    ).scalar_one())
    mapped_terms = int(db.execute(
        text("SELECT COUNT(*) FROM term WHERE standard_term_code IS NOT NULL AND deleted_at IS NULL")
    ).scalar_one())
    l1_nodes = int(db.execute(
        text("SELECT COUNT(*) FROM ontology_node WHERE layer='L1'")
    ).scalar_one())
    return {
        "total": sum(by_type.values()),
        "byType": {k: by_type.get(k, 0) for k in ELEMENT_TYPES},
        "byStatus": {"internalStandard": by_status.get("standard", 0),
                     "dodOfficial": by_status.get("dod_official", 0)},
        "elementTypeLabels": ELEMENT_TYPES,
        "aliasCount": aliases,
        "runningTermCount": running_terms,
        "standardMappedTermCount": mapped_terms,
        "l1NodeCount": l1_nodes,
        "linkedOntologyNodes": linked,
        "dm2Relations": len(dm2_contract()),
    }

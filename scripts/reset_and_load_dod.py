"""M33：清空以往业务知识数据，重建 DM2 基础本体并真实引接 DoD JP 1-02 术语。

严格按用户要求执行：
1. 备份现有真实库（sqlite3 backup，不破坏原文件）
2. 应用 018 迁移
3. 清空以往术语/本体/实例/抽取/复核/快照等派生知识数据；保留文档原文、段落、
   译文、文档关系、用户、审计日志、视图定义
4. 严格核实并重建 DM2 12 数据组 + 37 关系基础本体（L0 冻结）
5. 引接内部中英双语标准术语（278 条，提供中文锚点）
6. 引接 data_sources/dod_terms.source.json 配置的 JP 1-02 权威术语
   - 3,532 条正式术语 -> standard_term + term + L1 领域本体节点 + R02 挂载 L0
   - 5,677 条缩写 -> term + term_alt_label（抽取命中别名，不生成节点）
   - 1,250 别名 + 1,246 See also -> 权威语义关联
7. 写审计日志与引接报告

用法：先停后端服务，再执行本脚本，然后重启后端。
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.migrate import migrate
from app.domain.services import audit_service, dm2_foundation_service, standard_terminology_service

DB = ROOT / "backend" / "data" / "kg_real.db"
DOD_DATA = ROOT / "backend" / "data" / "dod_terms.json"
BILINGUAL_DATA = ROOT / "backend" / "data" / "standard_terminology.json"
REPORT = ROOT / "data_sources" / "dod" / "load_report.json"

CLEAR_TABLES = [
    "term_see_also", "standard_term_alias", "standard_term", "dm2_foundation_audit",
    "term_alignment_candidate", "term_mapping", "term_extraction_job",
    "extraction_term_adoption", "term_ontology_link", "term_alt_label", "term",
    "ontology_edge", "ontology_node",
    "instance_duplicate_candidate", "instance_relation_edit", "instance_relation",
    "instance_evidence", "instance_node_link", "instance_domain", "instance_view",
    "instance_task", "instance",
    "extraction_domain_check", "extraction_result", "extraction_job", "evidence",
    "review_decision", "review_queue", "conflict_report",
    "impact_instance", "impact_view", "impact_analysis", "knowledge_subset",
    "knowledge_lifecycle", "kb_stat_snapshot", "chat_message", "chat_session",
    "doctrine_profile", "idempotency_store",
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def backup() -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = DB.parent / f"kg_real.pre-m33-{stamp}.db"
    src = sqlite3.connect(str(DB))
    dst = sqlite3.connect(str(dest))
    src.backup(dst)
    dst.close()
    src.close()
    # 同时备份 WAL/SHM（如存在）以保持一致性快照
    for suffix in ("-wal", "-shm"):
        p = Path(str(DB) + suffix)
        if p.exists():
            shutil.copy2(p, str(dest) + suffix)
    return dest


def clear(db) -> dict[str, int]:
    counts: dict[str, int] = {}
    for tbl in CLEAR_TABLES:
        exists = db.execute(text(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=:t"
        ), {"t": tbl}).first()
        if not exists:
            continue
        n = int(db.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one())
        db.execute(text(f"DELETE FROM {tbl}"))
        counts[tbl] = n
    db.commit()
    return counts


def main() -> None:
    if not DOD_DATA.exists():
        raise RuntimeError("缺少 DoD 术语引接数据，请先运行 scripts/ingest_dod_terms.py")
    bak = backup()
    engine = create_engine(f"sqlite:///{DB}")
    applied = migrate(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    now = _now()

    cleared = clear(db)

    # 1) 严格重建 DM2 12 数据组 + 37 关系基础本体
    foundation = dm2_foundation_service.harden(db, normalize=False)
    db.execute(text(
        "INSERT INTO dm2_foundation_audit(checked_at,group_count,relation_count,l0_edge_count,ok,report_json) "
        "VALUES(:t,:g,:r,:e,:o,:j)"
    ), {"t": now, "g": 12, "r": 37, "e": foundation["l0Edges"]["total"],
        "o": 1, "j": json.dumps(foundation, ensure_ascii=False)})
    db.commit()
    l0 = {r[0]: int(r[1]) for r in db.execute(
        text("SELECT data_group,id FROM ontology_node WHERE layer='L0'")
    ).all()}
    assert len(l0) == 12, "L0 必须严格为 12 数据组"

    # 2) 引接内部中英双语标准术语（中文锚点）
    bilingual = json.loads(BILINGUAL_DATA.read_text(encoding="utf-8"))
    for t in bilingual["terms"]:
        standard_terminology_service._upsert_standard_term(db, t)
        standard_terminology_service._sync_term_and_ontology(db, t=t, l0=l0, user_id=1)
    db.commit()

    # 3) 引接 DoD JP 1-02 权威术语
    dod = json.loads(DOD_DATA.read_text(encoding="utf-8"))
    std_by_en: dict[str, int] = {}
    for r in db.execute(text("SELECT id,canonical_en FROM standard_term")).all():
        if r[1]:
            std_by_en[str(r[1]).strip().lower()] = int(r[0])
    term_by_code: dict[str, int] = {r[1]: int(r[0]) for r in db.execute(
        text("SELECT id,standard_term_code FROM term WHERE standard_term_code IS NOT NULL")
    ).all() if r[1]}

    formal_imported = 0
    abbrev_imported = 0
    node_imported = 0
    edge_imported = 0
    alias_imported = 0
    seealso_imported = 0
    bilingual_merged = 0
    unmatched_groups: set[str] = set()

    for t in dod["terms"]:
        en = t["canonicalEn"]
        en_key = en.strip().lower()
        zh = t["canonicalZh"] or en
        group = t["dm2Group"]
        l0_id = l0.get(group)
        if not l0_id:
            unmatched_groups.add(group)
        code = t["termCode"]
        src_ref = f"{dod['sourceConfig']} | {t['sourceRef']}"
        ev = json.dumps(t["classificationEvidence"], ensure_ascii=False)
        is_abbrev = bool(t["isAbbrev"])
        is_std = not is_abbrev and t["status"] == "dod_official"

        if is_std:
            # 若与内部双语锚点同英文主名，合并到同一 standard_term 与 term，保留中文译名
            sid = std_by_en.get(en_key)
            if sid:
                db.execute(text(
                    "UPDATE standard_term SET definition_en=:de,source_config=:sc,"
                    "source_authority=:sa,classification_evidence=:ev,pdf_verified=:pv,"
                    "bilingual_anchor=1,source_ref=:sr,updated_at=:u WHERE id=:id"
                ), {"de": t["definitionEn"], "sc": dod["sourceConfig"],
                    "sa": dod["authority"], "ev": ev, "pv": int(t["pdfVerified"]),
                    "sr": src_ref, "u": now, "id": sid})
                bilingual_merged += 1
                tid = term_by_code.get(code)
            else:
                r = db.execute(text(
                    "INSERT INTO standard_term(term_code,canonical_zh,canonical_en,element_type,"
                    "dm2_group,dm2_relation_code,semantic_role,definition_zh,definition_en,"
                    "source_ref,source_config,source_authority,classification_evidence,"
                    "pdf_verified,bilingual_anchor,status,classification,created_at,updated_at) "
                    "VALUES(:c,:z,:e,:et,:g,:rc,'SR-01',:dz,:de,:sr,:sc,:sa,:ev,:pv,0,"
                    "'dod_official',0,:ca,:ua)"
                ), {"c": code, "z": zh, "e": en, "et": t["elementType"], "g": group,
                    "rc": t["dm2RelationCode"], "dz": t["definitionZh"],
                    "de": t["definitionEn"], "sr": src_ref, "sc": dod["sourceConfig"],
                    "sa": dod["authority"], "ev": ev, "pv": int(t["pdfVerified"]),
                    "ca": now, "ua": now})
                sid = int(r.lastrowid)
                std_by_en[en_key] = sid
                tid = None
            if tid is None:
                r = db.execute(text(
                    "INSERT INTO term(source,canonical,language,label_en,workflow_status,definition,"
                    "domain,classification,created_at,updated_at,element_type,standard_term_code,"
                    "dm2_relation_code) VALUES('seed',:z,'en',:e,'confirmed',:df,:g,0,:ca,:ua,"
                    ":et,:sc,:rc)"
                ), {"z": zh, "e": en, "df": t["definitionEn"], "g": group,
                    "ca": now, "ua": now, "et": t["elementType"], "sc": code,
                    "rc": t["dm2RelationCode"]})
                tid = int(r.lastrowid)
                term_by_code[code] = tid
            else:
                db.execute(text(
                    "UPDATE term SET definition=:df,domain=:g,element_type=:et,"
                    "standard_term_code=:sc,dm2_relation_code=:rc,updated_at=:u WHERE id=:id"
                ), {"df": t["definitionEn"], "g": group, "et": t["elementType"],
                    "sc": code, "rc": t["dm2RelationCode"], "u": now, "id": tid})
            # L1 领域本体节点，R02 挂载到 DM2 L0 数据组
            iri = f"dod:jp102:{code}"
            r = db.execute(text(
                "INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"
                "semantic_role,definition,source_ref,frozen,created_at,element_type,"
                "standard_term_code) VALUES(:c,:i,:z,:e,'L1',:g,'SR-01',:df,:sr,0,:ca,:et,:sc)"
            ), {"c": code, "i": iri, "z": zh, "e": en, "g": group,
                "df": t["definitionEn"], "sr": src_ref, "ca": now,
                "et": t["elementType"], "sc": code})
            nid = int(r.lastrowid)
            node_imported += 1
            db.execute(text(
                "INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,"
                "created_by,created_at) VALUES(:t,:n,'realizes',1,:ca)"
            ), {"t": tid, "n": nid, "ca": now})
            if l0_id:
                db.execute(text(
                    "INSERT INTO ontology_edge(source_id,target_id,relation_code,impl_status,"
                    "source_ref,created_at) VALUES(:s,:t,'R02','implemented',:sr,:ca)"
                ), {"s": nid, "t": l0_id, "sr": src_ref, "ca": now})
                edge_imported += 1
            formal_imported += 1
        else:
            # 缩写独立词：作为抽取命中词条与别名，不建 L1 节点避免图谱爆炸
            r = db.execute(text(
                "INSERT INTO term(source,canonical,language,label_en,workflow_status,definition,"
                "domain,classification,created_at,updated_at,element_type,standard_term_code) "
                "VALUES('seed',:z,'en',:e,'confirmed',:df,:g,0,:ca,:ua,'entity',:sc)"
            ), {"z": en, "e": en, "df": t["definitionEn"], "g": group,
                "ca": now, "ua": now, "sc": code})
            tid = int(r.lastrowid)
            term_by_code[code] = tid
            abbrev_imported += 1

        for a in t["aliases"]:
            db.execute(text(
                "INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "
                "VALUES(:t,:l,:lt,'en')"
            ), {"t": tid, "l": a["label"], "lt": a["aliasType"]})
            alias_imported += 1
        if is_std:
            db.execute(text(
                "INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "
                "VALUES(:t,:l,'synonym','en')"
            ), {"t": tid, "l": en})
        for sa in t["seeAlso"]:
            db.execute(text(
                "INSERT OR IGNORE INTO term_see_also(source_term_code,target_label,source_ref) "
                "VALUES(:s,:t,:r)"
            ), {"s": code, "t": sa, "r": t["sourceRef"]})
            seealso_imported += 1

    db.commit()

    report = {
        "at": now,
        "backup": str(bak),
        "appliedMigrations": applied,
        "clearedTables": cleared,
        "foundation": foundation,
        "internalBilingualTerms": len(bilingual["terms"]),
        "dodFormalImported": formal_imported,
        "dodAbbrevImported": abbrev_imported,
        "l1NodesCreated": node_imported,
        "r02MountEdges": edge_imported,
        "aliasesImported": alias_imported,
        "seeAlsoImported": seealso_imported,
        "bilingualMerged": bilingual_merged,
        "unmatchedGroups": sorted(unmatched_groups),
        "finalCounts": {tbl: int(db.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one())
                        for tbl in ["standard_term", "standard_term_alias", "term",
                                    "term_alt_label", "term_ontology_link", "ontology_node",
                                    "ontology_edge", "term_see_also", "document", "paragraph"]},
    }
    audit_service.record(db, 1, "system", "dod_terms_reset_and_load", "standard_term",
                         after={"formal": formal_imported, "abbrev": abbrev_imported,
                                "foundation": "12 groups / 37 relations", "backup": str(bak)})
    db.commit()
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    db.close()
    engine.dispose()


if __name__ == "__main__":
    main()

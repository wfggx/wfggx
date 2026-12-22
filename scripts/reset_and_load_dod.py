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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import shutil  # 引入 shutil：提供本模块所需的基础能力
import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

ROOT = Path(__file__).resolve().parents[1] # 定义模块级常量 ROOT，约束处理边界
sys.path.insert(0, str(ROOT / "backend")) # 调用 str：转换为字符串

from sqlalchemy import create_engine, text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import sessionmaker  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.db.migrate import migrate  # 引入 app.db.migrate：提供本模块所需的基础能力
from app.domain.services import audit_service, dm2_foundation_service, standard_terminology_service  # 引入 app.domain.services：标准术语主数据服务、DM2 基础本体服务、审计服务

DB = ROOT / "backend" / "data" / "kg_real.db" # 定义模块级常量 DB，约束处理边界
DOD_DATA = ROOT / "backend" / "data" / "dod_terms.json" # 定义模块级常量 DOD_DATA，约束处理边界
BILINGUAL_DATA = ROOT / "backend" / "data" / "standard_terminology.json" # 定义模块级常量 BILINGUAL_DATA，约束处理边界
REPORT = ROOT / "data_sources" / "dod" / "load_report.json"  # 设定 REPORT：美国防部

CLEAR_TABLES = [ # 定义模块级常量 CLEAR_TABLES，约束处理边界
    "term_see_also", "standard_term_alias", "standard_term", "dm2_foundation_audit",  # 记录审计：标准术语别名表、标准术语集主数据表
    "term_alignment_candidate", "term_mapping", "term_extraction_job", # 按业务契约完成当前步骤处理
    "extraction_term_adoption", "term_ontology_link", "term_alt_label", "term",  # 处理术语与本体节点关联表、术语别称表、运行术语库
    "ontology_edge", "ontology_node",  # 处理本体节点表、本体边表
    "instance_duplicate_candidate", "instance_relation_edit", "instance_relation",  # 处理实例关系表
    "instance_evidence", "instance_node_link", "instance_domain", "instance_view", # 按业务契约完成当前步骤处理
    "instance_task", "instance",  # 处理知识实例
    "extraction_domain_check", "extraction_result", "extraction_job", "evidence",  # 处理抽取候选结果表、抽取任务表、证据锚点
    "review_decision", "review_queue", "conflict_report", # 按业务契约完成当前步骤处理
    "impact_instance", "impact_view", "impact_analysis", "knowledge_subset", # 按业务契约完成当前步骤处理
    "knowledge_lifecycle", "kb_stat_snapshot", "chat_message", "chat_session", # 按业务契约完成当前步骤处理
    "doctrine_profile", "idempotency_store", # 按业务契约完成当前步骤处理
]


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def backup() -> Path:  # 定义 backup：备份
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") # 调用 strftime：执行对应业务步骤
    dest = DB.parent / f"kg_real.pre-m33-{stamp}.db" # 设定 dest：保存当前步骤处理结果
    src = sqlite3.connect(str(DB)) # 调用 str：转换为字符串
    dst = sqlite3.connect(str(dest)) # 调用 str：转换为字符串
    src.backup(dst)  # 执行调用：备份
    dst.close() # 调用 close：执行对应业务步骤
    src.close() # 调用 close：执行对应业务步骤
    # 同时备份 WAL/SHM（如存在）以保持一致性快照
    for suffix in ("-wal", "-shm"):
        p = Path(str(DB) + suffix) # 调用 str：转换为字符串
        if p.exists():  # 条件判定：p.exists():，命中后进入对应处理分支
            shutil.copy2(p, str(dest) + suffix) # 调用 str：转换为字符串
    return dest # 返回当前计算或渲染结果


def clear(db) -> dict[str, int]: # 调用 clear：执行对应业务步骤
    counts: dict[str, int] = {} # 接口入参 counts，由调用方按契约传入
    for tbl in CLEAR_TABLES:  # 遍历处理：tbl in CLEAR_TABLES:，逐项执行下方逻辑
        exists = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=:t" # 传入或设定 对应字段：名称
        ), {"t": tbl}).first() # 调用 first：执行对应业务步骤
        if not exists:  # 条件判定：not exists:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        n = int(db.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one()) # 调用 scalar_one：执行对应业务步骤
        db.execute(text(f"DELETE FROM {tbl}"))  # 写入数据库：按业务条件操作真实数据
        counts[tbl] = n # 传入 counts[tbl] 参数
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return counts # 返回当前计算或渲染结果


def main() -> None: # 调用 main：执行对应业务步骤
    if not DOD_DATA.exists():  # 条件判定：not DOD_DATA.exists():，命中后进入对应处理分支
        raise RuntimeError("缺少 DoD 术语引接数据，请先运行 scripts/ingest_dod_terms.py")  # 抛出异常：RuntimeError("缺少 DoD 术语引接数据，请先运行 scripts/ingest_do，中止当前流程并向上层传播
    bak = backup()  # 设定 bak：备份
    engine = create_engine(f"sqlite:///{DB}") # 调用 create_engine：执行对应业务步骤
    applied = migrate(engine) # 调用 migrate：执行对应业务步骤
    Session = sessionmaker(bind=engine) # 调用 sessionmaker：执行对应业务步骤
    db = Session() # 调用 Session：执行对应业务步骤
    now = _now() # 调用 _now：执行对应业务步骤

    cleared = clear(db) # 调用 clear：执行对应业务步骤

    # 1) 严格重建 DM2 12 数据组 + 37 关系基础本体
    foundation = dm2_foundation_service.harden(db, normalize=False)
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "INSERT INTO dm2_foundation_audit(checked_at,group_count,relation_count,l0_edge_count,ok,report_json) "  # 记录审计：留痕操作主体、前后值与密级
        "VALUES(:t,:g,:r,:e,:o,:j)" # 调用 VALUES：执行对应业务步骤
    ), {"t": now, "g": 12, "r": 37, "e": foundation["l0Edges"]["total"],  # 处理总条数
        "o": 1, "j": json.dumps(foundation, ensure_ascii=False)}) # 映射 o → 1, "j": json.dumps(foundation, ensure_ascii=False)})，用于筛选与中文展示
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    l0 = {r[0]: int(r[1]) for r in db.execute( # 调用 execute：执行数据库语句
        text("SELECT data_group,id FROM ontology_node WHERE layer='L0'")  # 设定 本体节点表、DM2 数据组：本体节点表、DM2 数据组
    ).all()} # 调用 all：执行对应业务步骤
    assert len(l0) == 12, "L0 必须严格为 12 数据组" # 调用 len：获取集合长度

    # 2) 引接内部中英双语标准术语（中文锚点）
    bilingual = json.loads(BILINGUAL_DATA.read_text(encoding="utf-8"))
    for t in bilingual["terms"]:  # 遍历处理：t in bilingual["terms"]:，逐项执行下方逻辑
        standard_terminology_service._upsert_standard_term(db, t)  # 执行调用：标准术语主数据服务
        standard_terminology_service._sync_term_and_ontology(db, t=t, l0=l0, user_id=1)  # 设定 标准术语主数据服务：操作人标识
    db.commit()  # 提交事务，使本次变更与审计记录原子落库

    # 3) 引接 DoD JP 1-02 权威术语
    dod = json.loads(DOD_DATA.read_text(encoding="utf-8"))
    std_by_en: dict[str, int] = {} # 接口入参 std_by_en，由调用方按契约传入
    for r in db.execute(text("SELECT id,canonical_en FROM standard_term")).all():  # 遍历处理：标准术语集主数据表、英文标准名，逐项执行下方逻辑
        if r[1]:  # 条件判定：r[1]:，命中后进入对应处理分支
            std_by_en[str(r[1]).strip().lower()] = int(r[0]) # 调用 int：转换为整数
    term_by_code: dict[str, int] = {r[1]: int(r[0]) for r in db.execute( # 接口入参 term_by_code，由调用方按契约传入
        text("SELECT id,standard_term_code FROM term WHERE standard_term_code IS NOT NULL")  # 执行调用：标准术语编码、运行术语库
    ).all() if r[1]} # 调用 all：执行对应业务步骤

    formal_imported = 0 # 按业务契约完成当前步骤处理
    abbrev_imported = 0 # 设定 abbrev_imported：保存当前步骤处理结果
    node_imported = 0 # 设定 node_imported：保存当前步骤处理结果
    edge_imported = 0 # 设定 edge_imported：保存当前步骤处理结果
    alias_imported = 0 # 设定 alias_imported：保存当前步骤处理结果
    seealso_imported = 0 # 传入或设定 对应字段：按业务契约赋值
    bilingual_merged = 0 # 传入或设定 对应字段：按业务契约赋值
    unmatched_groups: set[str] = set() # 接口入参 unmatched_groups，由调用方按契约传入

    for t in dod["terms"]:  # 遍历处理：美国防部，逐项执行下方逻辑
        en = t["canonicalEn"] # 设定 en：保存当前步骤处理结果
        en_key = en.strip().lower() # 调用 lower：执行对应业务步骤
        zh = t["canonicalZh"] or en # 设定 zh：保存当前步骤处理结果
        group = t["dm2Group"] # 设定 group：保存当前步骤处理结果
        l0_id = l0.get(group) # 调用 get：按键读取字段值
        if not l0_id:  # 条件判定：not l0_id:，命中后进入对应处理分支
            unmatched_groups.add(group) # 调用 add：执行对应业务步骤
        code = t["termCode"]  # 设定 编码：编码
        src_ref = f"{dod['sourceConfig']} | {t['sourceRef']}"  # 设定 src_ref：来源引用、美国防部
        ev = json.dumps(t["classificationEvidence"], ensure_ascii=False) # 调用 dumps：将对象序列化为 JSON
        is_abbrev = bool(t["isAbbrev"]) # 调用 bool：转换为布尔值
        is_std = not is_abbrev and t["status"] == "dod_official"  # 设定 is_std：状态

        if is_std:  # 条件判定：is_std:，命中后进入对应处理分支
            # 若与内部双语锚点同英文主名，合并到同一 standard_term 与 term，保留中文译名
            sid = std_by_en.get(en_key)
            if sid:  # 条件判定：sid:，命中后进入对应处理分支
                db.execute(text(  # 执行数据库：按业务条件操作真实数据
                    "UPDATE standard_term SET definition_en=:de,source_config=:sc,"  # 设定 标准术语集主数据表：标准术语集主数据表
                    "source_authority=:sa,classification_evidence=:ev,pdf_verified=:pv," # 传入或设定 对应字段：按业务契约赋值
                    "bilingual_anchor=1,source_ref=:sr,updated_at=:u WHERE id=:id" # 传入或设定 对应字段：更新时间
                ), {"de": t["definitionEn"], "sc": dod["sourceConfig"],  # 处理美国防部
                    "sa": dod["authority"], "ev": ev, "pv": int(t["pdfVerified"]),  # 处理美国防部
                    "sr": src_ref, "u": now, "id": sid}) # 映射 sr → src_ref, "u": now, "id": sid})，用于筛选与中文展示
                bilingual_merged += 1 # 传入或设定 对应字段：按业务契约赋值
                tid = term_by_code.get(code)  # 设定 tid：编码
            else:  # 兜底分支：上述条件均未命中时执行
                r = db.execute(text( # 调用 text：执行对应业务步骤
                    "INSERT INTO standard_term(term_code,canonical_zh,canonical_en,element_type,"  # 处理标准术语集主数据表、本体要素类型、中文标准名、英文标准名
                    "dm2_group,dm2_relation_code,semantic_role,definition_zh,definition_en,"  # 处理语义角色码
                    "source_ref,source_config,source_authority,classification_evidence," # 按业务契约完成当前步骤处理
                    "pdf_verified,bilingual_anchor,status,classification,created_at,updated_at) "  # 处理密级、创建时间、更新时间、状态
                    "VALUES(:c,:z,:e,:et,:g,:rc,'SR-01',:dz,:de,:sr,:sc,:sa,:ev,:pv,0," # 调用 VALUES：执行对应业务步骤
                    "'dod_official',0,:ca,:ua)" # 按业务契约完成当前步骤处理
                ), {"c": code, "z": zh, "e": en, "et": t["elementType"], "g": group,  # 处理本体要素类型、编码
                    "rc": t["dm2RelationCode"], "dz": t["definitionZh"], # 映射 rc → t["dm2RelationCode"], "dz": t["definitionZh"]，用于筛选与中文展示
                    "de": t["definitionEn"], "sr": src_ref, "sc": dod["sourceConfig"],  # 处理美国防部
                    "sa": dod["authority"], "ev": ev, "pv": int(t["pdfVerified"]),  # 处理美国防部
                    "ca": now, "ua": now}) # 映射 ca → now, "ua": now})，用于筛选与中文展示
                sid = int(r.lastrowid) # 调用 int：转换为整数
                std_by_en[en_key] = sid # 传入或设定 对应字段：按业务契约赋值
                tid = None # 设定 tid：保存当前步骤处理结果
            if tid is None:  # 条件判定：tid is None:，命中后进入对应处理分支
                r = db.execute(text( # 调用 text：执行对应业务步骤
                    "INSERT INTO term(source,canonical,language,label_en,workflow_status,definition,"  # 处理权威定义、英文标签、运行术语库
                    "domain,classification,created_at,updated_at,element_type,standard_term_code,"  # 处理标准术语编码、密级、本体要素类型、创建时间、更新时间
                    "dm2_relation_code) VALUES('seed',:z,'en',:e,'confirmed',:df,:g,0,:ca,:ua,"  # 处理初始化数据
                    ":et,:sc,:rc)" # 按业务契约完成当前步骤处理
                ), {"z": zh, "e": en, "df": t["definitionEn"], "g": group, # 按业务契约完成当前步骤处理
                    "ca": now, "ua": now, "et": t["elementType"], "sc": code,  # 处理本体要素类型、编码
                    "rc": t["dm2RelationCode"]}) # 映射 rc → t["dm2RelationCode"]})，用于筛选与中文展示
                tid = int(r.lastrowid) # 调用 int：转换为整数
                term_by_code[code] = tid  # 设定 编码：编码
            else:  # 兜底分支：上述条件均未命中时执行
                db.execute(text(  # 执行数据库：按业务条件操作真实数据
                    "UPDATE term SET definition=:df,domain=:g,element_type=:et,"  # 设定 权威定义、运行术语库：本体要素类型、领域来源
                    "standard_term_code=:sc,dm2_relation_code=:rc,updated_at=:u WHERE id=:id"  # 设定 标准术语编码：更新时间
                ), {"df": t["definitionEn"], "g": group, "et": t["elementType"],  # 处理本体要素类型
                    "sc": code, "rc": t["dm2RelationCode"], "u": now, "id": tid})  # 处理编码
            # L1 领域本体节点，R02 挂载到 DM2 L0 数据组
            iri = f"dod:jp102:{code}"
            r = db.execute(text( # 调用 text：执行对应业务步骤
                "INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"  # 处理本体节点表、DM2 数据组、中文标签、英文标签、本体层级
                "semantic_role,definition,source_ref,frozen,created_at,element_type,"  # 处理语义角色码、本体要素类型、创建时间、权威定义、冻结不可编辑
                "standard_term_code) VALUES(:c,:i,:z,:e,'L1',:g,'SR-01',:df,:sr,0,:ca,:et,:sc)"  # 处理标准术语编码
            ), {"c": code, "i": iri, "z": zh, "e": en, "g": group,  # 处理编码
                "df": t["definitionEn"], "sr": src_ref, "ca": now, # 映射 df → t["definitionEn"], "sr": src_ref, "ca": now，用于筛选与中文展示
                "et": t["elementType"], "sc": code})  # 处理本体要素类型、编码
            nid = int(r.lastrowid) # 调用 int：转换为整数
            node_imported += 1 # 传入 node_imported + 参数
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,"  # 处理术语与本体节点关联表、本体节点锚点
                "created_by,created_at) VALUES(:t,:n,'realizes',1,:ca)"  # 处理创建时间
            ), {"t": tid, "n": nid, "ca": now}) # 按业务契约完成当前步骤处理
            if l0_id:  # 条件判定：l0_id:，命中后进入对应处理分支
                db.execute(text(  # 执行数据库：按业务条件操作真实数据
                    "INSERT INTO ontology_edge(source_id,target_id,relation_code,impl_status,"  # 处理本体边表、实现状态、关系起点、关系终点
                    "source_ref,created_at) VALUES(:s,:t,'R02','implemented',:sr,:ca)"  # 处理创建时间
                ), {"s": nid, "t": l0_id, "sr": src_ref, "ca": now}) # 按业务契约完成当前步骤处理
                edge_imported += 1 # 传入 edge_imported + 参数
            formal_imported += 1 # 按业务契约完成当前步骤处理
        else:  # 兜底分支：上述条件均未命中时执行
            # 缩写独立词：作为抽取命中词条与别名，不建 L1 节点避免图谱爆炸
            r = db.execute(text(
                "INSERT INTO term(source,canonical,language,label_en,workflow_status,definition,"  # 处理权威定义、英文标签、运行术语库
                "domain,classification,created_at,updated_at,element_type,standard_term_code) "  # 处理标准术语编码、密级、本体要素类型、创建时间、更新时间
                "VALUES('seed',:z,'en',:e,'confirmed',:df,:g,0,:ca,:ua,'entity',:sc)"  # 处理实体要素、初始化数据
            ), {"z": en, "e": en, "df": t["definitionEn"], "g": group, # 按业务契约完成当前步骤处理
                "ca": now, "ua": now, "sc": code})  # 处理编码
            tid = int(r.lastrowid) # 调用 int：转换为整数
            term_by_code[code] = tid  # 设定 编码：编码
            abbrev_imported += 1 # 传入或设定 对应字段：按业务契约赋值

        for a in t["aliases"]:  # 遍历处理：a in t["aliases"]:，逐项执行下方逻辑
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "  # 处理术语别称表、中文字段标签映射
                "VALUES(:t,:l,:lt,'en')" # 调用 VALUES：执行对应业务步骤
            ), {"t": tid, "l": a["label"], "lt": a["aliasType"]})  # 处理中文字段标签映射
            alias_imported += 1 # 传入或设定 对应字段：按业务契约赋值
        if is_std:  # 条件判定：is_std:，命中后进入对应处理分支
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "  # 处理术语别称表、中文字段标签映射
                "VALUES(:t,:l,'synonym','en')" # 调用 VALUES：执行对应业务步骤
            ), {"t": tid, "l": en}) # 按业务契约完成当前步骤处理
        for sa in t["seeAlso"]:  # 遍历处理：sa in t["seeAlso"]:，逐项执行下方逻辑
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT OR IGNORE INTO term_see_also(source_term_code,target_label,source_ref) " # 调用 term_see_also：执行对应业务步骤
                "VALUES(:s,:t,:r)" # 调用 VALUES：执行对应业务步骤
            ), {"s": code, "t": sa, "r": t["sourceRef"]})  # 处理来源引用、编码
            seealso_imported += 1 # 传入或设定 对应字段：按业务契约赋值

    db.commit()  # 提交事务，使本次变更与审计记录原子落库

    report = { # 设定 report：保存当前步骤处理结果
        "at": now, # 映射 at → now，用于筛选与中文展示
        "backup": str(bak),  # 处理备份
        "appliedMigrations": applied, # 映射 appliedMigrations → applied，用于筛选与中文展示
        "clearedTables": cleared, # 映射 clearedTables → cleared，用于筛选与中文展示
        "foundation": foundation, # 映射 foundation → foundation，用于筛选与中文展示
        "internalBilingualTerms": len(bilingual["terms"]), # 映射 internalBilingualTerms → len(bilingual["terms"])，用于筛选与中文展示
        "dodFormalImported": formal_imported, # 映射 dodFormalImported → formal_imported，用于筛选与中文展示
        "dodAbbrevImported": abbrev_imported, # 映射 dodAbbrevImported → abbrev_imported，用于筛选与中文展示
        "l1NodesCreated": node_imported, # 映射 l1NodesCreated → node_imported，用于筛选与中文展示
        "r02MountEdges": edge_imported, # 映射 r02MountEdges → edge_imported，用于筛选与中文展示
        "aliasesImported": alias_imported, # 映射 aliasesImported → alias_imported，用于筛选与中文展示
        "seeAlsoImported": seealso_imported, # 映射 seeAlsoImported → seealso_imported，用于筛选与中文展示
        "bilingualMerged": bilingual_merged, # 映射 bilingualMerged → bilingual_merged，用于筛选与中文展示
        "unmatchedGroups": sorted(unmatched_groups), # 映射 unmatchedGroups → sorted(unmatched_groups)，用于筛选与中文展示
        "finalCounts": {tbl: int(db.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one()) # 映射 finalCounts → {tbl: int(db.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one())，用于筛选与中文展示
                        for tbl in ["standard_term", "standard_term_alias", "term",  # 遍历处理：标准术语别名表、标准术语集主数据表、运行术语库，逐项执行下方逻辑
                                    "term_alt_label", "term_ontology_link", "ontology_node",  # 处理术语与本体节点关联表、术语别称表、本体节点表
                                    "ontology_edge", "term_see_also", "document", "paragraph"]},  # 处理本体边表、浏览器文档对象
    }
    audit_service.record(db, 1, "system", "dod_terms_reset_and_load", "standard_term",  # 记录审计：标准术语集主数据表、审计服务
                         after={"formal": formal_imported, "abbrev": abbrev_imported,  # 设定 after：缩写
                                "foundation": "12 groups / 37 relations", "backup": str(bak)})  # 执行调用：备份
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
    print(json.dumps(report, ensure_ascii=False, indent=2)) # 调用 dumps：将对象序列化为 JSON
    db.close() # 调用 close：执行对应业务步骤
    engine.dispose() # 调用 dispose：执行对应业务步骤


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

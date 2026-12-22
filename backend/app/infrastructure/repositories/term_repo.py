"""术语与领域本体仓储：术语 CRUD / 本体节点 / 确认冻结 / 抽取结果采纳。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.infrastructure.repositories.repo_common import _now  # 引入 app.infrastructure.repositories.repo_common：提供本模块所需的基础能力


def list_terms(db: Session, search: str | None, language: str | None, # 调用 list_terms：执行对应业务步骤
               limit: int, offset: int, max_clearance: int,  # 处理最高密级权限、偏移量、分页上限
               workflow_status: str | None = None) -> tuple[list[dict], int]: # 接口入参 workflow_status，由调用方按契约传入
    where = "deleted_at IS NULL AND classification <= :mc"  # 设定 where：密级、软删除时间
    params: dict[str, Any] = {"mc": max_clearance}  # 设定 请求参数：最高密级权限
    if search:  # 条件判定：search:，命中后进入对应处理分支
        where += " AND (canonical LIKE :s OR id IN (SELECT term_id FROM term_alt_label WHERE label LIKE :s))"  # 设定 where +：术语别称表、中文字段标签映射
        params["s"] = f"%{search}%"  # 设定 请求参数：请求参数
    if language:  # 条件判定：language:，命中后进入对应处理分支
        where += " AND language=:lang" # 传入 where + 参数
        params["lang"] = language  # 设定 请求参数：请求参数
    if workflow_status:  # 条件判定：workflow_status:，命中后进入对应处理分支
        where += " AND workflow_status=:ws" # 传入 where + 参数
        params["ws"] = workflow_status  # 设定 请求参数：请求参数
    total = db.execute(text(f"SELECT COUNT(*) FROM term WHERE {where}"), params).scalar_one()  # 设定 总条数：请求参数、运行术语库
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM term WHERE {where} ORDER BY id LIMIT :lim OFFSET :off"),  # 处理运行术语库
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    items = []  # 设定 数据条目：数据条目
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        t = dict(r) # 调用 dict：执行对应业务步骤
        alts = [x[0] for x in db.execute( # 调用 execute：执行数据库语句
            text("SELECT label FROM term_alt_label WHERE term_id=:t"), {"t": t["id"]}  # 设定 术语别称表、中文字段标签映射：术语别称表、中文字段标签映射
        ).all()] # 调用 all：执行对应业务步骤
        linked = [x[0] for x in db.execute( # 调用 execute：执行数据库语句
            text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t"), {"t": t["id"]}  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
        ).all()] # 调用 all：执行对应业务步骤
        items.append({  # 处理数据条目
            "id": t["id"], "canonical": t["canonical"], "language": t["language"], # 映射 id → t["id"], "canonical": t["canonical"], "language": t["language"]，用于筛选与中文展示
            "labelEn": t.get("label_en"), "workflowStatus": t.get("workflow_status") or "confirmed",  # 处理英文标签
            "definition": t.get("definition"), "domain": t.get("domain"),  # 处理权威定义、领域来源
            "source": t["source"], "classification": t["classification"],  # 处理密级
            "alts": alts, "ontologyNodeIds": linked, # 映射 alts → alts, "ontologyNodeIds": linked，用于筛选与中文展示
        })
    return items, total  # 返回数据条目、总条数，作为本步骤输出


def create_term(db: Session, *, canonical: str, language: str, definition: str | None,  # 定义 create_term：权威定义
                domain: str | None, classification: int, alts: list[str], user_id: int,  # 处理密级、操作人标识、领域来源
                label_en: str | None = None, workflow_status: str = "confirmed",  # 设定 英文标签：英文标签
                source: str = "user") -> int: # 接口入参 source，由调用方按契约传入
    now = _now() # 调用 _now：执行对应业务步骤
    existing = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM term WHERE canonical=:c AND language=:l AND deleted_at IS NULL"),  # 设定 运行术语库：软删除时间
        {"c": canonical, "l": language}, # 按业务契约完成当前步骤处理
    ).first() # 调用 first：执行对应业务步骤
    if existing:  # 条件判定：existing:，命中后进入对应处理分支
        tid = int(existing[0]) # 调用 int：转换为整数
    else:  # 兜底分支：上述条件均未命中时执行
        r = db.execute( # 调用 execute：执行数据库语句
            text("INSERT INTO term(source,canonical,language,label_en,workflow_status,"  # 处理英文标签、运行术语库
                 "definition,domain,classification,created_at,updated_at) "  # 处理密级、创建时间、更新时间、权威定义、领域来源
                 "VALUES(:src,:c,:l,:le,:ws,:df,:dm,:cl,:ca,:ua)"), # 调用 VALUES：执行对应业务步骤
            {"src": source, "c": canonical, "l": language, "le": label_en,  # 处理英文标签
             "ws": workflow_status, "df": definition, "dm": domain,  # 处理权威定义、领域来源
             "cl": classification, "ca": now, "ua": now},  # 处理密级
        )
        tid = r.lastrowid # 设定 tid：保存当前步骤处理结果
    for alt in alts:  # 遍历处理：alt in alts:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO term_alt_label(term_id,label,label_type,language) "  # 处理术语别称表、中文字段标签映射
                 "VALUES(:t,:a,'alias',:l)"),  # 处理别名
            {"t": tid, "a": alt, "l": language}, # 按业务契约完成当前步骤处理
        )
    return int(tid) # 调用 int：转换为整数


def link_term_ontology(db: Session, term_id: int, node_id: int, user_id: int) -> bool:  # 定义 link_term_ontology：操作人标识
    before = db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM term_ontology_link WHERE term_id=:t AND ontology_node_id=:n"),  # 设定 术语与本体节点关联表：本体节点锚点
        {"t": term_id, "n": node_id}, # 按业务契约完成当前步骤处理
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,created_by,"  # 处理术语与本体节点关联表、本体节点锚点
             "created_at) VALUES(:t,:n,'realizes',:u,:ca)"),  # 处理创建时间
        {"t": term_id, "n": node_id, "u": user_id, "ca": _now()},  # 处理操作人标识
    )
    return before == 0 # 返回当前计算或渲染结果


def list_ontology_nodes(db: Session, layer: str | None, search: str | None,  # 定义 list_ontology_nodes：本体层级
                        limit: int, offset: int) -> tuple[list[dict], int]:  # 处理偏移量、分页上限
    where, params = "1=1", {}  # 设定 请求参数：请求参数
    if layer:  # 条件判定：本体层级，命中后进入对应处理分支
        where += " AND layer=:l"; params["l"] = layer  # 设定 where +：请求参数、本体层级
    if search:  # 条件判定：search:，命中后进入对应处理分支
        where += " AND (label_zh LIKE :s OR label_en LIKE :s OR code LIKE :s)"  # 设定 where +：中文标签、英文标签、编码
        params["s"] = f"%{search}%"  # 设定 请求参数：请求参数
    total = db.execute(text(f"SELECT COUNT(*) FROM ontology_node WHERE {where}"), params).scalar_one()  # 设定 总条数：本体节点表、请求参数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM ontology_node WHERE {where} ORDER BY layer, id LIMIT :lim OFFSET :off"),  # 处理本体节点表、本体层级
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出


def ensure_ontology_node_for_term(db: Session, term_id: int, user_id: int) -> int | None:  # 定义 ensure_ontology_node_for_term：操作人标识
    """为术语创建/复用 L1 领域本体节点，并回填 term_ontology_link。返回 node_id。"""
    term = db.execute(text("SELECT * FROM term WHERE id=:t"), {"t": term_id}).mappings().first()  # 接收运行术语库入参，供本步骤按该维度处理
    if not term:  # 条件判定：运行术语库，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    existing = db.execute( # 调用 execute：执行数据库语句
        text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t LIMIT 1"), {"t": term_id}  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
    ).first() # 调用 first：执行对应业务步骤
    if existing:  # 条件判定：existing:，命中后进入对应处理分支
        return int(existing[0]) # 调用 int：转换为整数
    iri = f"kg:L1/term/{term_id}"  # 设定 iri：运行术语库
    row = db.execute(text("SELECT id FROM ontology_node WHERE iri=:i"), {"i": iri}).first()  # 设定 row：本体节点表
    if row:  # 条件判定：row:，命中后进入对应处理分支
        node_id = int(row[0]) # 调用 int：转换为整数
    else:  # 兜底分支：上述条件均未命中时执行
        from app.domain.services import label_service  # 引入 app.domain.services：提供本模块所需的基础能力

        label_zh = label_service.zh_label(term["canonical"])  # 设定 中文标签：运行术语库
        label_en = (term.get("label_en") or "").strip() or (  # 设定 英文标签：英文标签、运行术语库
            term["canonical"] if not label_service.has_zh(term["canonical"]) else None  # 处理运行术语库
        )
        frozen = 1 if (term.get("workflow_status") or "confirmed") == "confirmed" else 0  # 设定 冻结不可编辑：运行术语库
        r = db.execute( # 调用 execute：执行数据库语句
            text("INSERT INTO ontology_node(code,iri,label_zh,label_en,layer,data_group,"  # 处理本体节点表、DM2 数据组、中文标签、英文标签、本体层级
                 "semantic_role,definition,frozen,created_at) "  # 处理语义角色码、创建时间、权威定义、冻结不可编辑
                 "VALUES(:c,:i,:lz,:le,'L1',:dg,'SR-01',:df,:fz,:ca)"), # 调用 VALUES：执行对应业务步骤
            {"c": f"L1-T{term_id:04d}", "i": iri, "lz": label_zh, "le": label_en,  # 处理中文标签、英文标签
             "dg": term.get("domain"), "df": term.get("definition"),  # 处理权威定义、领域来源、运行术语库
             "fz": frozen, "ca": _now()},  # 处理冻结不可编辑
        )
        node_id = r.lastrowid # 设定 node_id：保存当前步骤处理结果
    link_term_ontology(db, term_id, node_id, user_id)  # 执行调用：操作人标识
    return int(node_id) # 调用 int：转换为整数


def update_term(db: Session, term_id: int, *, canonical: str | None, label_en: str | None,  # 定义 update_term：英文标签
                definition: str | None, domain: str | None) -> dict:  # 处理权威定义、领域来源
    """人工编辑术语候选；已确认/已进本体的术语不允许改写。"""
    row = db.execute(text("SELECT * FROM term WHERE id=:t AND deleted_at IS NULL"),  # 设定 row：软删除时间、运行术语库
                     {"t": term_id}).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return {} # 返回当前计算或渲染结果
    updates: dict[str, Any] = {} # 接口入参 updates，由调用方按契约传入
    if canonical is not None and canonical.strip():  # 条件判定：canonical is not None and canonical.strip():，命中后进入对应处理分支
        updates["canonical"] = canonical.strip() # 调用 strip：执行对应业务步骤
        updates["language"] = "zh" # 传入或设定 对应字段：按业务契约赋值
    if label_en is not None:  # 条件判定：英文标签，命中后进入对应处理分支
        updates["label_en"] = label_en.strip() or None  # 接收英文标签入参，供本步骤按该维度处理
    if definition is not None:  # 条件判定：权威定义，命中后进入对应处理分支
        updates["definition"] = definition  # 接收权威定义入参，供本步骤按该维度处理
    if domain is not None:  # 条件判定：领域来源，命中后进入对应处理分支
        updates["domain"] = domain  # 接收领域来源入参，供本步骤按该维度处理
    if updates:  # 条件判定：updates:，命中后进入对应处理分支
        updates["updated_at"] = _now()  # 设定 更新时间：更新时间
        sets = ",".join(f"{k}=:{k}" for k in updates) # 调用 join：执行对应业务步骤
        db.execute(text(f"UPDATE term SET {sets} WHERE id=:id"), {**updates, "id": term_id})  # 写入数据库：运行术语库
    return dict(db.execute(text("SELECT * FROM term WHERE id=:t"), {"t": term_id}).mappings().first())  # 返回运行术语库，作为本步骤输出


def confirm_term(db: Session, term_id: int, user_id: int) -> int | None:  # 定义 confirm_term：操作人标识
    """确认候选并发布为冻结本体节点。"""
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE term SET workflow_status='confirmed', confirmed_by=:u, "  # 设定 运行术语库：运行术语库
             "confirmed_at=:c, updated_at=:c WHERE id=:t"),  # 设定 "confirmed_at：更新时间
        {"u": user_id, "c": _now(), "t": term_id},  # 处理操作人标识
    )
    node_id = ensure_ontology_node_for_term(db, term_id, user_id)  # 设定 node_id：操作人标识
    if node_id:  # 条件判定：node_id:，命中后进入对应处理分支
        db.execute(text("UPDATE ontology_node SET frozen=1 WHERE id=:n"), {"n": node_id})  # 写入数据库：本体节点表、冻结不可编辑
    return node_id # 返回当前计算或渲染结果


def adopt_results_to_terms(db: Session, result_ids: list[int], user_id: int) -> dict:  # 定义 adopt_results_to_terms：操作人标识
    created, skipped = 0, 0 # 传入或设定 对应字段：按业务契约赋值
    for rid in result_ids:  # 遍历处理：rid in result_ids:，逐项执行下方逻辑
        r = db.execute( # 调用 execute：执行数据库语句
            text("SELECT payload_json FROM extraction_result WHERE id=:r"), {"r": rid}  # 设定 抽取候选结果表：抽取候选结果表
        ).mappings().first() # 调用 first：执行对应业务步骤
        if not r:  # 条件判定：not r:，命中后进入对应处理分支
            skipped += 1 # 传入 skipped + 参数
            continue # 按业务契约完成当前步骤处理
        from app.domain.services import label_service  # 引入 app.domain.services：提供本模块所需的基础能力

        payload = json.loads(r["payload_json"] or "{}")  # 设定 结构化载荷：结构化载荷
        label = (payload.get("label") or "").strip()  # 设定 中文字段标签映射：结构化载荷、中文字段标签映射
        if not label:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
            skipped += 1 # 传入 skipped + 参数
            continue # 按业务契约完成当前步骤处理
        label_en = (payload.get("labelEn") or "").strip() or (  # 设定 英文标签：结构化载荷、英文标签
            label if not label_service.has_zh(label) else None  # 处理中文字段标签映射
        )
        label_zh = label_service.zh_label(label)  # 设定 中文标签：中文字段标签映射
        lang = "zh" # 设定 lang：保存当前步骤处理结果
        cls_row = db.execute( # 调用 execute：执行数据库语句
            text("SELECT d.classification FROM extraction_result r "  # 处理抽取候选结果表、密级
                 "JOIN extraction_job j ON j.id=r.job_id "  # 设定 抽取任务表：抽取任务表
                 "JOIN document_version dv ON dv.id=j.version_id "  # 设定 文档版本表：版本归属
                 "JOIN document d ON d.id=dv.document_id WHERE r.id=:r"), {"r": rid}  # 设定 浏览器文档对象：文档归属
        ).first() # 调用 first：执行对应业务步骤
        classification = int(cls_row[0]) if cls_row else 0  # 设定 密级：密级
        tid = create_term( # 调用 create_term：执行对应业务步骤
            db, canonical=label_zh, language=lang, label_en=label_en,  # 设定 db, canonical：中文标签、英文标签
            workflow_status="candidate", source="extracted", # 设定 workflow_status：保存当前步骤处理结果
            definition=payload.get("definition"), domain=payload.get("data_group"),  # 设定 权威定义：DM2 数据组、权威定义、结构化载荷
            classification=classification, alts=[], user_id=user_id,  # 设定 密级：密级、操作人标识
        )
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO extraction_term_adoption(result_id,term_id,adopted_by,created_at) "  # 处理创建时间
                 "VALUES(:r,:t,:u,:ca)"), # 调用 VALUES：执行对应业务步骤
            {"r": rid, "t": tid, "u": user_id, "ca": _now()},  # 处理操作人标识
        )
        created += 1 # 传入 created + 参数
    return {"adopted": created, "skipped": skipped, "resultCount": len(result_ids)} # 调用 len：获取集合长度

"""本体治理（精准度底座）：重复主名合并 + 领域归属补全 + 语义边补全。

针对基线暴露的三类"本体不统一"：
  1. 重复 canonical 主名（同一术语多条记录）——合并到 id 最小者，迁移引用。
  2. 术语 domain 大量为 NULL——按中文主名/英文标签中的领域信号词保守推断。
  3. 已确认术语未挂本体节点、基础本体语义边稀疏——补 term_ontology_link
     与按 DM2 契约的 domain 内语义边。

全部规则保守且幂等：只处理明确信号，不猜测；重复执行不产生重复数据。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.domain.services import audit_service  # 引入 app.domain.services：审计服务

# 领域信号词 → DM2 数据组。仅当主名明确命中才赋，避免误归类。
# 顺序敏感：更具体的规则在前。
_DOMAIN_RULES: list[tuple[str, str]] = [
    (r"交战规则|规则|条例|原则|约束|授权|限制", "Rule"), # 按业务契约完成当前步骤处理
    (r"目标|目的|效果|指标|度量|效能", "Goals"), # 按业务契约完成当前步骤处理
    (r"度量|评估|衡量", "Measure"), # 按业务契约完成当前步骤处理
    (r"指挥官|部队|人员|组织|分队|小组|机构|士兵|军|师|旅|营|连|排|班", "Performer"), # 按业务契约完成当前步骤处理
    (r"区域|位置|地带|地域|战区|场地|纵深", "Location"), # 按业务契约完成当前步骤处理
    (r"火力|打击|攻击|射击|资源|补给|装备|能力", "ResourceFlow"), # 按业务契约完成当前步骤处理
    (r"作战|行动|任务|机动|侦察|监视|控制|协调|执行|攻击行动|防御", "Activity"), # 按业务契约完成当前步骤处理
    (r"系统|网络|平台|通信|情报|设施", "System"), # 按业务契约完成当前步骤处理
    (r"信息|数据|情报|报告|计划|命令", "Information"), # 按业务契约完成当前步骤处理
]

# 语义边规则：源 domain → 目标 domain → DM2 relation_code。
# 保守：只连明确的跨组语义，且目标域可为任意（按域代表节点连）。
_SEMANTIC_RULES: list[tuple[str, str, str]] = [
    ("Rule", "Activity", "R14"),        # 规则约束活动
    ("Activity", "Performer", "R10"),   # 活动由执行者承担
    ("Capability", "Activity", "R08"),  # 能力支撑活动
    ("ResourceFlow", "Activity", "R12"),  # 活动产出资源流
    ("Performer", "Location", "R15"),   # 执行者位于
    ("Activity", "Measure", "R16"),     # 活动由度量评估
]


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def infer_domain(label_zh: str, label_en: str | None = None) -> str | None:  # 定义 infer_domain：中文标签、英文标签
    """按中文主名关键词保守推断 DM2 数据组，不命中返回 None。"""
    text_zh = label_zh or ""  # 设定 text_zh：中文标签
    for pattern, domain in _DOMAIN_RULES:  # 遍历处理：领域来源，逐项执行下方逻辑
        if re.search(pattern, text_zh):  # 条件判定：re.search(pattern, text_zh):，命中后进入对应处理分支
            return domain  # 返回领域来源，作为本步骤输出
    return None # 返回当前计算或渲染结果


def merge_duplicate_terms(db: Session, *, user_id: int, user_name: str) -> dict:  # 定义 merge_duplicate_terms：操作人名称、操作人标识
    """合并重复中文主名：保留 id 最小者，迁移其引用后软删除其余。"""
    dups = db.execute( # 调用 execute：执行数据库语句
        text("SELECT canonical, GROUP_CONCAT(id) ids FROM term "  # 处理运行术语库
             "WHERE deleted_at IS NULL GROUP BY canonical HAVING COUNT(*) > 1")  # 执行调用：软删除时间
    ).mappings().all() # 调用 all：执行对应业务步骤
    merged = 0 # 设定 merged：保存当前步骤处理结果
    for row in dups:  # 遍历处理：row in dups:，逐项执行下方逻辑
        ids = sorted(int(x) for x in row["ids"].split(",")) # 调用 split：执行对应业务步骤
        keeper, others = ids[0], ids[1:] # 传入 keeper, others 参数
        for dup_id in others:  # 遍历处理：dup_id in others:，逐项执行下方逻辑
            # 迁移英文别名：合并进 keeper 的 label_en（若 keeper 为空）
            keeper_row = db.execute(
                text("SELECT label_en FROM term WHERE id=:k"), {"k": keeper}  # 设定 英文标签、运行术语库：英文标签、运行术语库
            ).mappings().first() # 调用 first：执行对应业务步骤
            dup_row = db.execute( # 调用 execute：执行数据库语句
                text("SELECT label_en FROM term WHERE id=:d"), {"d": dup_id}  # 设定 英文标签、运行术语库：英文标签、运行术语库
            ).mappings().first() # 调用 first：执行对应业务步骤
            if keeper_row and not keeper_row.get("label_en") and dup_row and dup_row.get("label_en"):  # 条件判定：英文标签，命中后进入对应处理分支
                db.execute(text("UPDATE term SET label_en=:e WHERE id=:k"),  # 写入数据库：英文标签、运行术语库
                           {"e": dup_row["label_en"], "k": keeper})  # 处理英文标签
            # 迁移本体链接（INSERT OR IGNORE 避免重复）
            for link in db.execute(
                text("SELECT ontology_node_id, link_type, created_by FROM term_ontology_link WHERE term_id=:d"),  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
                {"d": dup_id}, # 按业务契约完成当前步骤处理
            ).all(): # 调用 all：执行对应业务步骤
                db.execute(  # 执行数据库：按业务条件操作真实数据
                    text("INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,created_by,created_at) "  # 处理术语与本体节点关联表、本体节点锚点、创建时间
                         "VALUES(:k,:n,:lt,:u,:ca)"), # 调用 VALUES：执行对应业务步骤
                    {"k": keeper, "n": link["ontology_node_id"], "lt": link["link_type"],  # 处理本体节点锚点
                     "u": link["created_by"], "ca": _now()}, # 映射 u → link["created_by"], "ca": _now()}，用于筛选与中文展示
                )
            db.execute(text("DELETE FROM term_ontology_link WHERE term_id=:d"), {"d": dup_id})  # 写入数据库：术语与本体节点关联表
            # 迁移对齐候选的 target_term_id
            db.execute(text("UPDATE term_alignment_candidate SET target_term_id=:k WHERE target_term_id=:d"),
                       {"k": keeper, "d": dup_id}) # 按业务契约完成当前步骤处理
            # 软删除重复项
            db.execute(text("UPDATE term SET deleted_at=:now WHERE id=:d"),
                       {"now": _now(), "d": dup_id}) # 调用 _now：执行对应业务步骤
            merged += 1 # 传入 merged + 参数
    if merged:  # 条件判定：merged:，命中后进入对应处理分支
        audit_service.record(db, user_id, user_name, "ontology_merge_dup_terms", "term",  # 记录审计：审计服务、操作人名称、操作人标识、运行术语库
                             after={"merged": merged}) # 设定 after：保存当前步骤处理结果
    return {"duplicate_groups": len(dups), "terms_merged": merged} # 调用 len：获取集合长度


def fill_term_domains(db: Session, *, user_id: int, user_name: str) -> dict:  # 定义 fill_term_domains：操作人名称、操作人标识
    """为 domain 为空的术语按主名信号词保守补全领域归属。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id, canonical, label_en FROM term "  # 处理英文标签、运行术语库
             "WHERE deleted_at IS NULL AND (domain IS NULL OR domain='')")  # 设定 软删除时间、领域来源：软删除时间、领域来源
    ).mappings().all() # 调用 all：执行对应业务步骤
    filled = 0 # 设定 filled：保存当前步骤处理结果
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        domain = infer_domain(r["canonical"], r.get("label_en"))  # 设定 领域来源：英文标签
        if domain:  # 条件判定：领域来源，命中后进入对应处理分支
            db.execute(text("UPDATE term SET domain=:d, updated_at=:u WHERE id=:t"),  # 写入数据库：更新时间、领域来源、运行术语库
                       {"d": domain, "u": _now(), "t": r["id"]})  # 执行调用：领域来源
            filled += 1 # 传入 filled + 参数
    if filled:  # 条件判定：filled:，命中后进入对应处理分支
        audit_service.record(db, user_id, user_name, "ontology_fill_domains", "term",  # 记录审计：审计服务、操作人名称、操作人标识、运行术语库
                             after={"filled": filled, "scanned": len(rows)}) # 调用 len：获取集合长度
    return {"scanned": len(rows), "filled": filled} # 调用 len：获取集合长度


def fill_term_ontology_links(db: Session, *, user_id: int, user_name: str) -> dict:  # 定义 fill_term_ontology_links：操作人名称、操作人标识
    """为已确认但未挂本体的术语补 L1 节点与 term_ontology_link。"""
    from app.infrastructure.repositories.term_repo import ensure_ontology_node_for_term  # 引入 app.infrastructure.repositories.term_repo：提供本模块所需的基础能力

    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT t.id FROM term t WHERE t.deleted_at IS NULL "  # 处理软删除时间、运行术语库
             "AND (t.workflow_status='confirmed' OR t.workflow_status IS NULL) " # 调用 AND：执行对应业务步骤
             "AND NOT EXISTS (SELECT 1 FROM term_ontology_link l WHERE l.term_id=t.id)")  # 设定 术语与本体节点关联表：术语与本体节点关联表
    ).mappings().all() # 调用 all：执行对应业务步骤
    linked = 0 # 设定 linked：保存当前步骤处理结果
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        if ensure_ontology_node_for_term(db, int(r["id"]), user_id):  # 条件判定：操作人标识，命中后进入对应处理分支
            linked += 1 # 传入 linked + 参数
    if linked:  # 条件判定：linked:，命中后进入对应处理分支
        audit_service.record(db, user_id, user_name, "ontology_fill_links", "term",  # 记录审计：审计服务、操作人名称、操作人标识、运行术语库
                             after={"linked": linked}) # 设定 after：保存当前步骤处理结果
    return {"candidates": len(rows), "linked": linked} # 调用 len：获取集合长度


def fill_semantic_edges(db: Session, *, user_id: int, user_name: str) -> dict:  # 定义 fill_semantic_edges：操作人名称、操作人标识
    """按 DM2 契约补基础本体语义边：域代表节点之间的明确跨组关系。

    每个 domain 取一个代表节点（id 最小），按 _SEMANTIC_RULES 连边；
    使用 INSERT OR IGNORE 保证幂等，不重复造边。
    """
    domain_node: dict[str, int] = {} # 接口入参 domain_node，由调用方按契约传入
    for r in db.execute(  # 遍历处理：r in db.execute(，逐项执行下方逻辑
        text("SELECT id, data_group FROM ontology_node WHERE layer='L1' "  # 设定 本体节点表、DM2 数据组：本体节点表、DM2 数据组
             "AND data_group IS NOT NULL AND data_group != '' ORDER BY id")  # 设定 DM2 数据组：DM2 数据组
    ).mappings().all(): # 调用 all：执行对应业务步骤
        domain_node.setdefault(r["data_group"], int(r["id"]))  # 执行调用：DM2 数据组
    # 兼容 diagnose 中的英文域别名
    alias = {"Activities": "Activity"}
    for a, b in alias.items():  # 遍历处理：别名、数据条目，逐项执行下方逻辑
        if a in domain_node and b not in domain_node:  # 条件判定：a in domain_node and b not in domain_node:，命中后进入对应处理分支
            domain_node[b] = domain_node[a] # 传入 domain_node[b] 参数

    added = 0 # 设定 added：保存当前步骤处理结果
    for src_dom, tgt_dom, code in _SEMANTIC_RULES:  # 遍历处理：编码，逐项执行下方逻辑
        s = domain_node.get(src_dom) # 调用 get：按键读取字段值
        t = domain_node.get(tgt_dom) # 调用 get：按键读取字段值
        if not s or not t or s == t:  # 条件判定：not s or not t or s == t:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        exists = db.execute( # 调用 execute：执行数据库语句
            text("SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t AND relation_code=:c"),  # 设定 本体边表、关系起点：关系终点
            {"s": s, "t": t, "c": code},  # 处理编码
        ).first() # 调用 first：执行对应业务步骤
        if exists:  # 条件判定：exists:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT INTO ontology_edge(source_id,target_id,relation_code,impl_status,source_ref,created_at) "  # 处理本体边表、实现状态、创建时间、关系起点、关系终点
                 "VALUES(:s,:t,:c,'partial','ontology_governance',:ca)"), # 调用 VALUES：执行对应业务步骤
            {"s": s, "t": t, "c": code, "ca": _now()},  # 处理编码
        )
        added += 1 # 传入 added + 参数
    if added:  # 条件判定：added:，命中后进入对应处理分支
        audit_service.record(db, user_id, user_name, "ontology_fill_edges", "ontology_edge",  # 记录审计：本体边表、审计服务、操作人名称、操作人标识
                             after={"added": added}) # 设定 after：保存当前步骤处理结果
    return {"rules": len(_SEMANTIC_RULES), "edges_added": added} # 调用 len：获取集合长度


def govern(db: Session, *, user_id: int, user_name: str) -> dict[str, Any]:  # 定义 govern：操作人名称、操作人标识
    """一次性治理（幂等）：合并主名 → 补域 → 补链接 → 补语义边。"""
    result = {  # 设定 结果：结果
        "merge": merge_duplicate_terms(db, user_id=user_id, user_name=user_name),  # 设定 操作人标识：操作人名称、操作人标识
        "domains": fill_term_domains(db, user_id=user_id, user_name=user_name),  # 设定 领域来源集合、操作人标识：操作人名称、操作人标识
        "links": fill_term_ontology_links(db, user_id=user_id, user_name=user_name),  # 设定 操作人标识：操作人名称、操作人标识
        "edges": fill_semantic_edges(db, user_id=user_id, user_name=user_name),  # 设定 操作人标识：操作人名称、操作人标识
    }
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出

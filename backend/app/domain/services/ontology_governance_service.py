"""本体治理（精准度底座）：重复主名合并 + 领域归属补全 + 语义边补全。

针对基线暴露的三类"本体不统一"：
  1. 重复 canonical 主名（同一术语多条记录）——合并到 id 最小者，迁移引用。
  2. 术语 domain 大量为 NULL——按中文主名/英文标签中的领域信号词保守推断。
  3. 已确认术语未挂本体节点、基础本体语义边稀疏——补 term_ontology_link
     与按 DM2 契约的 domain 内语义边。

全部规则保守且幂等：只处理明确信号，不猜测；重复执行不产生重复数据。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.domain.services import audit_service

# 领域信号词 → DM2 数据组。仅当主名明确命中才赋，避免误归类。
# 顺序敏感：更具体的规则在前。
_DOMAIN_RULES: list[tuple[str, str]] = [
    (r"交战规则|规则|条例|原则|约束|授权|限制", "Rule"),
    (r"目标|目的|效果|指标|度量|效能", "Goals"),
    (r"度量|评估|衡量", "Measure"),
    (r"指挥官|部队|人员|组织|分队|小组|机构|士兵|军|师|旅|营|连|排|班", "Performer"),
    (r"区域|位置|地带|地域|战区|场地|纵深", "Location"),
    (r"火力|打击|攻击|射击|资源|补给|装备|能力", "ResourceFlow"),
    (r"作战|行动|任务|机动|侦察|监视|控制|协调|执行|攻击行动|防御", "Activity"),
    (r"系统|网络|平台|通信|情报|设施", "System"),
    (r"信息|数据|情报|报告|计划|命令", "Information"),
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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def infer_domain(label_zh: str, label_en: str | None = None) -> str | None:
    """按中文主名关键词保守推断 DM2 数据组，不命中返回 None。"""
    text_zh = label_zh or ""
    for pattern, domain in _DOMAIN_RULES:
        if re.search(pattern, text_zh):
            return domain
    return None


def merge_duplicate_terms(db: Session, *, user_id: int, user_name: str) -> dict:
    """合并重复中文主名：保留 id 最小者，迁移其引用后软删除其余。"""
    dups = db.execute(
        text("SELECT canonical, GROUP_CONCAT(id) ids FROM term "
             "WHERE deleted_at IS NULL GROUP BY canonical HAVING COUNT(*) > 1")
    ).mappings().all()
    merged = 0
    for row in dups:
        ids = sorted(int(x) for x in row["ids"].split(","))
        keeper, others = ids[0], ids[1:]
        for dup_id in others:
            # 迁移英文别名：合并进 keeper 的 label_en（若 keeper 为空）
            keeper_row = db.execute(
                text("SELECT label_en FROM term WHERE id=:k"), {"k": keeper}
            ).mappings().first()
            dup_row = db.execute(
                text("SELECT label_en FROM term WHERE id=:d"), {"d": dup_id}
            ).mappings().first()
            if keeper_row and not keeper_row.get("label_en") and dup_row and dup_row.get("label_en"):
                db.execute(text("UPDATE term SET label_en=:e WHERE id=:k"),
                           {"e": dup_row["label_en"], "k": keeper})
            # 迁移本体链接（INSERT OR IGNORE 避免重复）
            for link in db.execute(
                text("SELECT ontology_node_id, link_type, created_by FROM term_ontology_link WHERE term_id=:d"),
                {"d": dup_id},
            ).all():
                db.execute(
                    text("INSERT OR IGNORE INTO term_ontology_link(term_id,ontology_node_id,link_type,created_by,created_at) "
                         "VALUES(:k,:n,:lt,:u,:ca)"),
                    {"k": keeper, "n": link["ontology_node_id"], "lt": link["link_type"],
                     "u": link["created_by"], "ca": _now()},
                )
            db.execute(text("DELETE FROM term_ontology_link WHERE term_id=:d"), {"d": dup_id})
            # 迁移对齐候选的 target_term_id
            db.execute(text("UPDATE term_alignment_candidate SET target_term_id=:k WHERE target_term_id=:d"),
                       {"k": keeper, "d": dup_id})
            # 软删除重复项
            db.execute(text("UPDATE term SET deleted_at=:now WHERE id=:d"),
                       {"now": _now(), "d": dup_id})
            merged += 1
    if merged:
        audit_service.record(db, user_id, user_name, "ontology_merge_dup_terms", "term",
                             after={"merged": merged})
    return {"duplicate_groups": len(dups), "terms_merged": merged}


def fill_term_domains(db: Session, *, user_id: int, user_name: str) -> dict:
    """为 domain 为空的术语按主名信号词保守补全领域归属。"""
    rows = db.execute(
        text("SELECT id, canonical, label_en FROM term "
             "WHERE deleted_at IS NULL AND (domain IS NULL OR domain='')")
    ).mappings().all()
    filled = 0
    for r in rows:
        domain = infer_domain(r["canonical"], r.get("label_en"))
        if domain:
            db.execute(text("UPDATE term SET domain=:d, updated_at=:u WHERE id=:t"),
                       {"d": domain, "u": _now(), "t": r["id"]})
            filled += 1
    if filled:
        audit_service.record(db, user_id, user_name, "ontology_fill_domains", "term",
                             after={"filled": filled, "scanned": len(rows)})
    return {"scanned": len(rows), "filled": filled}


def fill_term_ontology_links(db: Session, *, user_id: int, user_name: str) -> dict:
    """为已确认但未挂本体的术语补 L1 节点与 term_ontology_link。"""
    from app.infrastructure.repositories.term_repo import ensure_ontology_node_for_term

    rows = db.execute(
        text("SELECT t.id FROM term t WHERE t.deleted_at IS NULL "
             "AND (t.workflow_status='confirmed' OR t.workflow_status IS NULL) "
             "AND NOT EXISTS (SELECT 1 FROM term_ontology_link l WHERE l.term_id=t.id)")
    ).mappings().all()
    linked = 0
    for r in rows:
        if ensure_ontology_node_for_term(db, int(r["id"]), user_id):
            linked += 1
    if linked:
        audit_service.record(db, user_id, user_name, "ontology_fill_links", "term",
                             after={"linked": linked})
    return {"candidates": len(rows), "linked": linked}


def fill_semantic_edges(db: Session, *, user_id: int, user_name: str) -> dict:
    """按 DM2 契约补基础本体语义边：域代表节点之间的明确跨组关系。

    每个 domain 取一个代表节点（id 最小），按 _SEMANTIC_RULES 连边；
    使用 INSERT OR IGNORE 保证幂等，不重复造边。
    """
    domain_node: dict[str, int] = {}
    for r in db.execute(
        text("SELECT id, data_group FROM ontology_node WHERE layer='L1' "
             "AND data_group IS NOT NULL AND data_group != '' ORDER BY id")
    ).mappings().all():
        domain_node.setdefault(r["data_group"], int(r["id"]))
    # 兼容 diagnose 中的英文域别名
    alias = {"Activities": "Activity"}
    for a, b in alias.items():
        if a in domain_node and b not in domain_node:
            domain_node[b] = domain_node[a]

    added = 0
    for src_dom, tgt_dom, code in _SEMANTIC_RULES:
        s = domain_node.get(src_dom)
        t = domain_node.get(tgt_dom)
        if not s or not t or s == t:
            continue
        exists = db.execute(
            text("SELECT 1 FROM ontology_edge WHERE source_id=:s AND target_id=:t AND relation_code=:c"),
            {"s": s, "t": t, "c": code},
        ).first()
        if exists:
            continue
        db.execute(
            text("INSERT INTO ontology_edge(source_id,target_id,relation_code,impl_status,source_ref,created_at) "
                 "VALUES(:s,:t,:c,'partial','ontology_governance',:ca)"),
            {"s": s, "t": t, "c": code, "ca": _now()},
        )
        added += 1
    if added:
        audit_service.record(db, user_id, user_name, "ontology_fill_edges", "ontology_edge",
                             after={"added": added})
    return {"rules": len(_SEMANTIC_RULES), "edges_added": added}


def govern(db: Session, *, user_id: int, user_name: str) -> dict[str, Any]:
    """一次性治理（幂等）：合并主名 → 补域 → 补链接 → 补语义边。"""
    result = {
        "merge": merge_duplicate_terms(db, user_id=user_id, user_name=user_name),
        "domains": fill_term_domains(db, user_id=user_id, user_name=user_name),
        "links": fill_term_ontology_links(db, user_id=user_id, user_name=user_name),
        "edges": fill_semantic_edges(db, user_id=user_id, user_name=user_name),
    }
    db.commit()
    return result

"""实例间语义关系推断（精准度底座：修复图谱稀疏）。

基线：526 个实例仅靠 instance→ontology 星型连接，无实例间横向关系。
本服务基于可追溯的共现证据保守推断实例间关系：
  - CO_PARAGRAPH：同段落证据命中（强信号）
  - SAME_TASK：同任务域（中信号）
  - SAME_ONTOLOGY：同本体族（弱信号，仅作补充）

幂等：UNIQUE(source,target,relation) + 先清后建的 source_ref 标记。
限制：每个实例最多保留 TOP_K 条，避免共现导致完全图爆炸。
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.domain.services import audit_service

TOP_K = 6
MIN_CONFIDENCE = 0.45


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def rebuild_instance_relations(db: Session, *, user_id: int, user_name: str) -> dict:
    """重建实例间关系表（先按 source_ref 清空推断边，再按证据重算）。"""
    now = _now()
    # 幂等：只清理由本服务推断的边（source_ref 标记）
    db.execute(text("DELETE FROM instance_relation WHERE source_ref LIKE 'infer:%'"))

    candidates: dict[tuple[int, int], dict] = {}

    def add(a: int, b: int, code: str, ref: str, conf: float) -> None:
        if a == b:
            return
        pair = _pair(a, b)
        # 取最高置信的关系
        prev = candidates.get(pair)
        if prev and prev["confidence"] >= conf:
            return
        candidates[pair] = {
            "source_id": pair[0], "target_id": pair[1],
            "relation_code": code, "source_ref": ref, "confidence": conf,
        }

    # 1) 同段落共现（强信号）：evidence 表里同 paragraph_id 的多个实例
    para_inst: dict[int, set[int]] = defaultdict(set)
    for r in db.execute(text(
        "SELECT paragraph_id, instance_id FROM evidence "
        "WHERE instance_id IS NOT NULL AND paragraph_id IS NOT NULL"
    )).all():
        para_inst[int(r[0])].add(int(r[1]))
    for para, insts in para_inst.items():
        members = sorted(insts)
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                add(a, b, "CO_PARAGRAPH", f"infer:para:{para}", 0.75)

    # 2) 同任务域（中信号）
    task_inst: dict[str, set[int]] = defaultdict(set)
    for r in db.execute(text("SELECT task_code, instance_id FROM instance_task")).all():
        task_inst[str(r[0])].add(int(r[1]))
    for code, insts in task_inst.items():
        members = sorted(insts)
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                add(a, b, "SAME_TASK", f"infer:task:{code}", 0.6)

    # 3) 同本体族（弱信号）
    onto_inst: dict[int, set[int]] = defaultdict(set)
    for r in db.execute(text(
        "SELECT ontology_node_id, instance_id FROM instance_node_link WHERE ontology_node_id IS NOT NULL"
    )).all():
        onto_inst[int(r[0])].add(int(r[1]))
    for nid, insts in onto_inst.items():
        members = sorted(insts)
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                add(a, b, "SAME_ONTOLOGY", f"infer:onto:{nid}", 0.5)

    # TOP_K 裁剪：按置信度排序，每个实例最多保留 TOP_K 条
    degree: dict[int, int] = defaultdict(int)
    ordered = sorted(candidates.values(), key=lambda x: -x["confidence"])
    kept = []
    for c in ordered:
        a, b = c["source_id"], c["target_id"]
        if degree[a] >= TOP_K or degree[b] >= TOP_K:
            continue
        degree[a] += 1
        degree[b] += 1
        kept.append(c)

    for c in kept:
        db.execute(
            text("INSERT OR REPLACE INTO instance_relation(source_id,target_id,relation_code,"
                 "source_ref,confidence,created_at) "
                 "VALUES(:source_id,:target_id,:relation_code,:source_ref,:confidence,:ca)"),
            {**c, "ca": now},
        )
    db.commit()
    result = {
        "pairs_candidates": len(candidates),
        "edges_kept": len(kept),
        "instances_touched": len(degree),
        "top_k": TOP_K,
    }
    audit_service.record(db, user_id, user_name, "graph_rebuild_instance_relations", "instance_relation",
                         after=result)
    db.commit()
    return result

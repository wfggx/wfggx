"""全要素整合后的重复/冲突检测与人工消解。

规则：
- 归一化中文主名/英文名后相同：同本体 → duplicate，异本体 → conflict。
- 同本体但名称不同、证据重叠 ≥2 段 → duplicate（疑似同一事实的不同表述）。
- 候选进入 instance_duplicate_candidate，人工 merge / dismiss / resolve。
- merge 仅用于 duplicate：保留 id 较小者，迁移证据/视图/域/任务/本体链接/人工关系绑定，
  软删重复实例并写审计；conflict 不自动合并，只能 resolve/dismiss。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.domain.services import audit_service


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _norm(value: str | None) -> str:
    return re.sub(r"[\s\W_]+", "", (value or "").strip().lower())


def _overlap(db: Session, a: int, b: int) -> int:
    row = db.execute(text(
        "SELECT COUNT(*) FROM (SELECT evidence_id FROM instance_evidence "
        "WHERE instance_id IN (:a,:b) GROUP BY evidence_id HAVING COUNT(*)=2)"
    ), {"a": a, "b": b}).scalar_one()
    return int(row)


def scan(db: Session, *, max_clearance: int, user_id: int) -> dict:
    """扫描当前可见实例，生成/更新重复与冲突候选。"""
    rows = db.execute(text(
        "SELECT id, label, label_en, ontology_node_id FROM instance "
        "WHERE deleted_at IS NULL AND classification<=:mc"
    ), {"mc": max_clearance}).mappings().all()
    instances = [dict(r) for r in rows]
    created = 0
    # 清理上一轮扫描产生的无证据重叠噪声候选（如“目标/战斗力”等泛化标签）
    db.execute(text(
        "DELETE FROM instance_duplicate_candidate WHERE status='pending' AND evidence_overlap<1"))
    max_candidates = 500

    def add(kind: str, a: int, b: int, label: str, sim: float) -> None:
        nonlocal created
        if a == b or created >= max_candidates:
            return
        src_a, src_b = sorted((a, b))
        ov = _overlap(db, src_a, src_b)
        # 证据锚点重叠是跨文档同物的最低可信信号；仅凭同名不建候选
        if ov < 1:
            return
        r = db.execute(text(
            "INSERT OR IGNORE INTO instance_duplicate_candidate"
            "(type,source_a,source_b,label,similarity,evidence_overlap,status,created_at) "
            "VALUES(:t,:a,:b,:l,:s,:o,'pending',:c)"
        ), {"t": kind, "a": src_a, "b": src_b, "l": label, "s": sim,
            "o": ov, "c": _now()})
        created += max(0, r.rowcount or 0)

    # 同名分组
    groups: dict[str, list[dict]] = {}
    for inst in instances:
        key = _norm(inst["label"]) or _norm(inst["label_en"])
        if key:
            groups.setdefault(key, []).append(inst)
    for key, items in groups.items():
        if len(items) < 2:
            continue
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                kind = "duplicate" if a["ontology_node_id"] == b["ontology_node_id"] else "conflict"
                sim = 1.0 if _norm(a["label"]) == _norm(b["label"]) else 0.85
                add(kind, int(a["id"]), int(b["id"]), a["label"] or b["label"], sim)

    # 同本体、证据重叠≥2 的异名疑似重复
    by_node: dict[int, list[dict]] = {}
    for inst in instances:
        if inst["ontology_node_id"]:
            by_node.setdefault(int(inst["ontology_node_id"]), []).append(inst)
    for items in by_node.values():
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                if _norm(a["label"]) == _norm(b["label"]):
                    continue  # 已由同名分组覆盖
                if _overlap(db, int(a["id"]), int(b["id"])) >= 2:
                    add("duplicate", int(a["id"]), int(b["id"]), a["label"], 0.8)

    db.commit()
    return {"scanned": len(instances), "newCandidates": created}


def list_candidates(db: Session, *, status: str | None = None,
                    page: int = 1, limit: int = 50) -> dict:
    where, params = [], {}
    if status:
        where.append("c.status=:s"); params["s"] = status
    wsql = " WHERE " + " AND ".join(where) if where else ""
    total = db.execute(text(
        f"SELECT COUNT(*) FROM instance_duplicate_candidate c{wsql}"), params).scalar_one()
    rows = db.execute(text(
        "SELECT c.*, a.label AS label_a, b.label AS label_b, "
        "d.title AS document_a, d2.title AS document_b "
        "FROM instance_duplicate_candidate c "
        "LEFT JOIN instance a ON a.id=c.source_a "
        "LEFT JOIN instance b ON b.id=c.source_b "
        "LEFT JOIN document_version dv ON dv.id=a.version_id "
        "LEFT JOIN document d ON d.id=dv.document_id "
        "LEFT JOIN document_version dv2 ON dv2.id=b.version_id "
        "LEFT JOIN document d2 ON d2.id=dv2.document_id "
        f"{wsql} ORDER BY c.id DESC LIMIT :l OFFSET :o"
    ), {**params, "l": limit, "o": max(0, (page - 1) * limit)}).mappings().all()
    return {"items": [dict(r) for r in rows], "total": int(total), "page": page, "limit": limit}


def decide(db: Session, candidate_id: int, *, decision: str,
           user_id: int, user_name: str) -> dict:
    row = db.execute(text(
        "SELECT * FROM instance_duplicate_candidate WHERE id=:i"), {"i": candidate_id}
    ).mappings().first()
    if not row:
        raise NotFoundError("重复/冲突候选不存在")
    cand = dict(row)
    if cand["status"] != "pending":
        raise ConflictError("该候选已处理")
    if decision not in {"merge", "dismiss", "resolve"}:
        raise BadRequestError("决策类型不合法")
    if decision == "merge" and cand["type"] != "duplicate":
        raise BadRequestError("冲突候选不能自动合并，请人工裁决后标记已处理")

    before = dict(cand)
    keep, drop = sorted((int(cand["source_a"]), int(cand["source_b"])))
    if decision == "merge":
        for table in ("instance_evidence", "instance_view", "instance_domain",
                      "instance_task", "instance_node_link"):
            cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()}
            if "instance_id" not in cols:
                continue
            # 显式按列迁移，避免 SELECT * 列数错位
            col_names = [c for c in cols if c != "instance_id"]
            col_sql = ",".join(col_names)
            db.execute(text(
                f"INSERT OR IGNORE INTO {table}(instance_id,{col_sql}) "
                f"SELECT :k,{col_sql} FROM {table} WHERE instance_id=:d"
            ), {"k": keep, "d": drop})
            db.execute(text(f"DELETE FROM {table} WHERE instance_id=:d"), {"d": drop})

        # 人工关系修订：先按保留端插入，再删除重复端记录
        rel_rows = db.execute(text(
            "SELECT view_code,source_id,target_id,relation_code,created_by,created_at "
            "FROM instance_relation_edit WHERE source_id=:d OR target_id=:d"
        ), {"d": drop}).mappings().all()
        db.execute(text(
            "DELETE FROM instance_relation_edit WHERE source_id=:d OR target_id=:d"), {"d": drop})
        for rel in rel_rows:
            s = keep if rel["source_id"] == drop else rel["source_id"]
            t = keep if rel["target_id"] == drop else rel["target_id"]
            if s == t:
                continue
            db.execute(text(
                "INSERT OR IGNORE INTO instance_relation_edit"
                "(view_code,source_id,target_id,relation_code,deleted,created_by,created_at) "
                "VALUES(:c,:s,:t,:r,0,:u,:ts)"
            ), {"c": rel["view_code"], "s": s, "t": t, "r": rel["relation_code"],
                "u": rel["created_by"] or user_id, "ts": rel["created_at"] or _now()})

        db.execute(text(
            "UPDATE view_node_binding SET object_id=:k, updated_at=:u "
            "WHERE object_type='instance' AND object_id=:d"
        ), {"k": keep, "d": drop, "u": _now()})
        db.execute(text("UPDATE instance SET deleted_at=:u WHERE id=:d"),
                   {"d": drop, "u": _now()})

    status = {"merge": "resolved", "resolve": "resolved", "dismiss": "dismissed"}[decision]
    db.execute(text(
        "UPDATE instance_duplicate_candidate SET status=:s,decided_at=:t,decided_by=:u "
        "WHERE id=:i"
    ), {"s": status, "t": _now(), "u": user_id, "i": candidate_id})
    after = dict(db.execute(text(
        "SELECT * FROM instance_duplicate_candidate WHERE id=:i"), {"i": candidate_id}
    ).mappings().first() or {})
    audit_service.record(db, user_id, user_name, "instance_duplicate_decide",
                         "instance_duplicate_candidate", resource_id=str(candidate_id),
                         before=before, after={**after, "decision": decision})
    db.commit()
    return after

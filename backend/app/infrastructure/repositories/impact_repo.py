"""影响分析仓储：闭包遍历 + 实例/视图关联 + 落库。"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def closure_nodes(db: Session, node_id: int, depth: int) -> list[dict]:
    """从节点出发，沿闭包取到 depth 的祖先与后代（排除重复）。"""
    rows = db.execute(
        text(
            "SELECT c.descendant_id AS nid, c.depth AS d, n.code, n.label_zh AS label, n.layer "
            "FROM ontology_closure c JOIN ontology_node n ON n.id=c.descendant_id "
            "WHERE c.ancestor_id=:n AND c.depth BETWEEN 0 AND :dep "
            "UNION "
            "SELECT c.ancestor_id AS nid, c.depth AS d, n.code, n.label_zh AS label, n.layer "
            "FROM ontology_closure c JOIN ontology_node n ON n.id=c.ancestor_id "
            "WHERE c.descendant_id=:n AND c.depth BETWEEN 0 AND :dep"
        ),
        {"n": node_id, "dep": depth},
    ).mappings().all()
    seen: dict[int, dict] = {}
    for r in rows:
        rec = dict(r)
        if rec["nid"] not in seen:
            rec["direction"] = "self" if rec["d"] == 0 else "related"
            seen[rec["nid"]] = rec
    return list(seen.values())


def instances_for_nodes(db: Session, node_ids: list[int], max_clearance: int) -> list[dict]:
    if not node_ids:
        return []
    ph = ",".join(f":n{i}" for i in range(len(node_ids)))
    params = {f"n{i}": n for i, n in enumerate(node_ids)}
    params["mc"] = max_clearance
    rows = db.execute(
        text(
            f"SELECT DISTINCT i.id, i.label, i.classification FROM instance i "
            f"LEFT JOIN instance_node_link il ON il.instance_id=i.id "
            f"WHERE (i.ontology_node_id IN ({ph}) OR il.ontology_node_id IN ({ph})) "
            f"AND i.classification <= :mc AND i.deleted_at IS NULL ORDER BY i.id"
        ),
        {**params, **{f"n{i}": n for i, n in enumerate(node_ids)}},
    ).mappings().all()
    return [dict(r) for r in rows]


def views_for_instances(db: Session, instance_ids: list[int]) -> list[str]:
    if not instance_ids:
        return []
    ph = ",".join(f":i{i}" for i in range(len(instance_ids)))
    rows = db.execute(
        text(f"SELECT DISTINCT view_code FROM instance_view WHERE instance_id IN ({ph}) ORDER BY view_code"),
        {f"i{i}": v for i, v in enumerate(instance_ids)},
    ).scalars().all()
    return list(rows)


def edges_for_nodes(db: Session, node_ids: list[int]) -> list[dict]:
    if not node_ids:
        return []
    ph = ",".join(f":n{i}" for i in range(len(node_ids)))
    params = {f"n{i}": n for i, n in enumerate(node_ids)}
    rows = db.execute(
        text(
            f"SELECT source_id, target_id, relation_code, impl_status FROM ontology_edge "
            f"WHERE source_id IN ({ph}) AND target_id IN ({ph})"
        ),
        {**params, **{f"n{i}": n for i, n in enumerate(node_ids)}},
    ).mappings().all()
    return [dict(r) for r in rows]


def get_instance(db: Session, iid: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM instance WHERE id=:i AND deleted_at IS NULL"), {"i": iid}
    ).mappings().first()
    return dict(row) if row else None


def get_view_id(db: Session, vid: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM dodaf_view WHERE id=:i"), {"i": vid}
    ).mappings().first()
    return dict(row) if row else None


def instance_nodes(db: Session, iid: int) -> list[int]:
    rows = db.execute(
        text("SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": iid}
    ).scalars().all()
    inst = get_instance(db, iid)
    ids = set(rows)
    if inst:
        ids.add(inst["ontology_node_id"])
    return [x for x in ids if x]


def save(db: Session, *, target_type: str, target_id: int, depth: int,
         result: dict, created_by: int | None) -> int:
    r = db.execute(
        text(
            "INSERT INTO impact_analysis(target_type,target_id,depth,result_json,created_by,created_at) "
            "VALUES(:t,:tid,:d,:r,:cb,:ca)"
        ),
        {"t": target_type, "tid": target_id, "d": depth,
         "r": json.dumps(result, ensure_ascii=False), "cb": created_by, "ca": _now()},
    )
    aid = r.lastrowid
    for iid in result.get("affectedInstanceIds", []):
        db.execute(
            text("INSERT OR IGNORE INTO impact_instance(analysis_id,instance_id) VALUES(:a,:i)"),
            {"a": aid, "i": iid},
        )
    for vc in result.get("affectedViews", []):
        db.execute(
            text("INSERT OR IGNORE INTO impact_view(analysis_id,view_code) VALUES(:a,:v)"),
            {"a": aid, "v": vc},
        )
    return int(aid)


def get(db: Session, aid: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM impact_analysis WHERE id=:i"), {"i": aid}
    ).mappings().first()
    return dict(row) if row else None

"""视图人工编辑仓储：投影之上的修订层（不改源数据）。"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load(db: Session, view_code: str) -> dict:
    nodes = db.execute(
        text("SELECT node_id, label, kind, group_name, x, y, deleted, size, color "
             "FROM view_node_edit WHERE view_code=:c ORDER BY id"),
        {"c": view_code},
    ).mappings().all()
    edges = db.execute(
        text("SELECT source, target, relation, deleted "
             "FROM view_edge_edit WHERE view_code=:c ORDER BY id"),
        {"c": view_code},
    ).mappings().all()
    return {
        "nodes": [{
            "nodeId": r["node_id"], "label": r["label"], "kind": r["kind"],
            "group": r["group_name"], "x": r["x"], "y": r["y"],
            "deleted": bool(r["deleted"]),
            "size": r["size"], "color": r["color"],
        } for r in nodes],
        "edges": [{
            "source": r["source"], "target": r["target"],
            "relation": r["relation"], "deleted": bool(r["deleted"]),
        } for r in edges],
    }


def save(db: Session, view_code: str, nodes: list[dict], edges: list[dict],
         user_id: int) -> dict:
    now = _now()
    for n in nodes:
        db.execute(text(
            "INSERT INTO view_node_edit(view_code,node_id,label,kind,group_name,x,y,deleted,size,color,updated_by,updated_at) "
            "VALUES(:c,:n,:l,:k,:g,:x,:y,:d,:sz,:co,:u,:t) "
            "ON CONFLICT(view_code,node_id) DO UPDATE SET "
            "label=excluded.label, kind=excluded.kind, group_name=excluded.group_name, "
            "x=excluded.x, y=excluded.y, deleted=excluded.deleted, "
            "size=excluded.size, color=excluded.color, "
            "updated_by=excluded.updated_by, updated_at=excluded.updated_at"
        ), {
            "c": view_code, "n": n["nodeId"], "l": n.get("label"),
            "k": n.get("kind"), "g": n.get("group"),
            "x": float(n["x"]), "y": float(n["y"]),
            "d": 1 if n.get("deleted") else 0, "u": user_id, "t": now,
            "sz": (float(n["size"]) if n.get("size") is not None else None),
            "co": n.get("color"),
        })
    for e in edges:
        db.execute(text(
            "INSERT INTO view_edge_edit(view_code,source,target,relation,deleted,created_by,created_at) "
            "VALUES(:c,:s,:t,:r,:d,:u,:ts) "
            "ON CONFLICT(view_code,source,target,relation) DO UPDATE SET "
            "deleted=excluded.deleted, created_by=excluded.created_by, created_at=excluded.created_at"
        ), {
            "c": view_code, "s": e["source"], "t": e["target"],
            "r": e.get("relation") or "manual",
            "d": 1 if e.get("deleted") else 0, "u": user_id, "ts": now,
        })
    return load(db, view_code)


def reset(db: Session, view_code: str) -> None:
    db.execute(text("DELETE FROM view_node_edit WHERE view_code=:c"), {"c": view_code})
    db.execute(text("DELETE FROM view_edge_edit WHERE view_code=:c"), {"c": view_code})

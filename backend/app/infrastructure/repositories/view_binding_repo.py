"""视图节点 → 知识库对象绑定仓储。

有主键节点（i<N>/i:<N>/o:<N>/t:<N>）由 ID 规则直接解析；
无主键节点（row:/col:/n/manual:/cell: 等）通过 view_node_binding 表绑定。
该映射让「在视图里改节点 = 改实例数据本体」成为可能。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

_INST_VIEW_RE = re.compile(r"^i(\d+)$")
_INST_GRAPH_RE = re.compile(r"^i:(\d+)$")
_ONTO_RE = re.compile(r"^o:(\d+)$")
_TERM_RE = re.compile(r"^t:(\d+)$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_intrinsic(node_id: str) -> tuple[str, int] | None:
    """按 ID 规则解析内建绑定（无需映射表）。返回 (object_type, object_id)。"""
    for pattern, kind in ((_INST_VIEW_RE, "instance"), (_INST_GRAPH_RE, "instance"),
                          (_ONTO_RE, "ontology"), (_TERM_RE, "term")):
        m = pattern.match(node_id)
        if m:
            return kind, int(m.group(1))
    return None


def resolve(db: Session, view_code: str, node_id: str) -> dict | None:
    """解析节点绑定的知识库对象。优先内建 ID 规则，其次查绑定表。"""
    intrinsic = parse_intrinsic(node_id)
    if intrinsic:
        return {"nodeId": node_id, "objectType": intrinsic[0], "objectId": intrinsic[1],
                "source": "intrinsic", "objectLabel": None}
    row = db.execute(text(
        "SELECT object_type, object_id, object_label FROM view_node_binding "
        "WHERE view_code=:c AND node_id=:n"
    ), {"c": view_code, "n": node_id}).mappings().first()
    if not row:
        return None
    return {"nodeId": node_id, "objectType": row["object_type"], "objectId": row["object_id"],
            "source": "binding", "objectLabel": row["object_label"]}


def resolve_many(db: Session, view_code: str, node_ids: list[str]) -> dict[str, dict]:
    """批量解析节点绑定。"""
    out: dict[str, dict] = {}
    for nid in set(node_ids):
        r = resolve(db, view_code, nid)
        if r:
            out[nid] = r
    return out


def load(db: Session, view_code: str) -> list[dict]:
    rows = db.execute(text(
        "SELECT node_id, object_type, object_id, object_label FROM view_node_binding "
        "WHERE view_code=:c ORDER BY id"
    ), {"c": view_code}).mappings().all()
    return [{"nodeId": r["node_id"], "objectType": r["object_type"],
             "objectId": r["object_id"], "objectLabel": r["object_label"]} for r in rows]


def bind(db: Session, view_code: str, node_id: str, object_type: str, object_id: int,
         object_label: str | None, user_id: int) -> dict:
    now = _now()
    db.execute(text(
        "INSERT INTO view_node_binding(view_code,node_id,object_type,object_id,object_label,"
        "created_by,created_at,updated_at) VALUES(:c,:n,:ot,:oid,:ol,:u,:ca,:ua) "
        "ON CONFLICT(view_code,node_id) DO UPDATE SET "
        "object_type=excluded.object_type, object_id=excluded.object_id, "
        "object_label=excluded.object_label, updated_at=excluded.updated_at"
    ), {"c": view_code, "n": node_id, "ot": object_type, "oid": object_id,
        "ol": object_label, "u": user_id, "ca": now, "ua": now})
    return {"nodeId": node_id, "objectType": object_type, "objectId": object_id,
            "objectLabel": object_label, "source": "binding"}


def unbind(db: Session, view_code: str, node_id: str) -> bool:
    r = db.execute(text("DELETE FROM view_node_binding WHERE view_code=:c AND node_id=:n"),
                   {"c": view_code, "n": node_id})
    return r.rowcount > 0


def object_exists(db: Session, object_type: str, object_id: int) -> bool:
    table = {"instance": "instance", "ontology": "ontology_node", "term": "term"}.get(object_type)
    if not table:
        return False
    cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()}
    where = "id=:i"
    if "deleted_at" in cols:
        where += " AND deleted_at IS NULL"
    elif "deleted" in cols:
        where += " AND COALESCE(deleted,0)=0"
    elif "is_deleted" in cols:
        where += " AND COALESCE(is_deleted,0)=0"
    return db.execute(text(f"SELECT 1 FROM {table} WHERE {where}"), {"i": object_id}).first() is not None


def object_label(db: Session, object_type: str, object_id: int) -> str | None:
    table, col = {
        "instance": ("instance", "label"),
        "ontology": ("ontology_node", "label_zh"),
        "term": ("term", "canonical"),
    }.get(object_type, (None, None))
    if not table:
        return None
    row = db.execute(text(f"SELECT {col} FROM {table} WHERE id=:i"), {"i": object_id}).first()
    return str(row[0]) if row else None

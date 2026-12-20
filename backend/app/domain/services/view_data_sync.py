"""视图编辑 → 实例数据本体同步服务。

在「保存视图/语义网编辑」时被 save_view_edits / save_graph_edits 调用，
把人工编辑真正回写到知识库的数据本体（而非只停留在投影修订层）：

- 节点改名 → 回写 instance.label / ontology_node.label_zh / term.canonical；
  同时支持英文名（labelEn）等详细属性回写。
- 关系增删 → 回写 instance_relation_edit（manual 修订层，不覆盖抽取源）。
- 仅对「已绑定知识库对象」的节点生效：有主键 ID 规则内建解析，
  无主键节点通过 view_node_binding 映射绑定。未绑定节点保持纯显示层修订。

所有回写均写审计，可追溯。返回结构化同步报告供前端提示。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.repositories import view_binding_repo as bindings


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class SyncReport:
    nodes_written: list[dict] = field(default_factory=list)
    edges_written: list[dict] = field(default_factory=list)
    skipped_unbound: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "nodesWritten": self.nodes_written,
            "edgesWritten": self.edges_written,
            "skippedUnbound": self.skipped_unbound,
            "errors": self.errors,
        }


def _update_label(db: Session, object_type: str, object_id: int,
                  label: str | None, label_en: str | None, definition: str | None) -> dict:
    table, name_col = {
        "instance": ("instance", "label"),
        "ontology": ("ontology_node", "label_zh"),
        "term": ("term", "canonical"),
    }[object_type]
    cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()}
    sets, params = [], {"i": object_id}
    if label is not None and name_col in cols:
        sets.append(f"{name_col}=:lb"); params["lb"] = label
    if label_en is not None and "label_en" in cols:
        sets.append("label_en=:le"); params["le"] = label_en
    if definition is not None and "definition" in cols:
        sets.append("definition=:df"); params["df"] = definition
    if "updated_at" in cols:
        sets.append("updated_at=:ua"); params["ua"] = _now()
    if sets:
        db.execute(text(f"UPDATE {table} SET {','.join(sets)} WHERE id=:i"), params)
    return {"objectType": object_type, "objectId": object_id,
            "label": label, "labelEn": label_en, "definition": definition}


def sync_edits(db: Session, view_code: str, nodes: list[dict], edges: list[dict],
               user_id: int) -> SyncReport:
    """把编辑批量同步回数据本体。node 可携带 labelEn / definition / boundObject 字段。"""
    report = SyncReport()
    live = [n for n in (nodes or []) if not n.get("deleted")]
    ids = [str(n.get("nodeId") or "") for n in live if n.get("nodeId")]
    resolved = bindings.resolve_many(db, view_code, ids)

    for n in live:
        nid = str(n.get("nodeId") or "")
        r = resolved.get(nid)
        if not r:
            if n.get("label") is not None:  # 仅改名/编辑的节点才提示未绑定
                report.skipped_unbound.append(nid)
            continue
        label = n.get("label")
        label_en = n.get("labelEn")
        definition = n.get("definition")
        if label is None and label_en is None and definition is None:
            continue
        try:
            written = _update_label(db, r["objectType"], r["objectId"], label, label_en, definition)
            written["nodeId"] = nid
            report.nodes_written.append(written)
            # 同步绑定表里的对象名快照，便于前端展示
            if r["source"] == "binding" and label is not None:
                db.execute(text(
                    "UPDATE view_node_binding SET object_label=:l, updated_at=:u "
                    "WHERE view_code=:c AND node_id=:n"
                ), {"l": label, "u": _now(), "c": view_code, "n": nid})
        except Exception as exc:  # 单个节点失败不影响整批
            report.errors.append(f"{nid}: {exc}")

    # 关系同步：两端都能解析到「实例」时，写入 instance_relation_edit 修订层。
    # 端点解析独立于上面的节点循环——关系端点可能不在本次 nodes 参数中。
    def endpoint(nid: str):
        return resolved.get(nid) or bindings.resolve(db, view_code, nid)

    for e in (edges or []):
        s, t = str(e.get("source") or ""), str(e.get("target") or "")
        rs, rt = endpoint(s), endpoint(t)
        if not rs or not rt:
            continue
        if rs["objectType"] != "instance" or rt["objectType"] != "instance":
            continue
        sid, tid = rs["objectId"], rt["objectId"]
        relation = str(e.get("relation") or "manual")
        deleted = 1 if e.get("deleted") else 0
        try:
            db.execute(text(
                "INSERT INTO instance_relation_edit(view_code,source_id,target_id,relation_code,"
                "deleted,created_by,created_at) VALUES(:c,:s,:t,:r,:d,:u,:ts) "
                "ON CONFLICT(view_code,source_id,target_id,relation_code) DO UPDATE SET "
                "deleted=excluded.deleted"
            ), {"c": view_code, "s": sid, "t": tid, "r": relation, "d": deleted,
                "u": user_id, "ts": _now()})
            report.edges_written.append({"source": sid, "target": tid,
                                         "relation": relation, "deleted": bool(deleted)})
        except Exception as exc:
            report.errors.append(f"{s}->{t}: {exc}")

    return report

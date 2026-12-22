"""实例仓储：instance + 四维归属（本体/证据/视图/领域/任务）。"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def promote(db: Session, *, ontology_node_id: int, label: str, label_en: str | None = None,
            layer: str | None,
            source_channel: str, confidence: float | None, version_id: int | None,
            result_id: int, classification: int, evidence_ids: list[int],
            node_links: list[int], views: list[str], domains: list[str],
            tasks: list[str], element_type: str | None = None) -> int:
    """approved 候选提升为正式实例，并写入四维归属。返回 instance_id。"""
    r = db.execute(
        text(
            "INSERT INTO instance(ontology_node_id,label,label_en,layer,source_channel,confidence,"
            "review_status,classification,lifecycle_state,version_id,result_id,element_type,"
            "created_at,updated_at) "
            "VALUES(:on,:lb,:lbe,:ly,:sc,:cf,'approved',:cl,'candidate',:vi,:ri,:et,:ca,:ua)"
        ),
        {"on": ontology_node_id, "lb": label, "lbe": label_en, "ly": layer, "sc": source_channel,
         "cf": confidence, "cl": classification, "vi": version_id, "ri": result_id,
         "et": element_type, "ca": _now(), "ua": _now()},
    )
    iid = r.lastrowid
    for eid in evidence_ids:
        db.execute(
            text("INSERT OR IGNORE INTO instance_evidence(instance_id,evidence_id) VALUES(:i,:e)"),
            {"i": iid, "e": eid},
        )
        db.execute(
            text("UPDATE evidence SET instance_id=:i WHERE id=:e"), {"i": iid, "e": eid}
        )
    for nid in node_links:
        db.execute(
            text("INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),
            {"i": iid, "n": nid},
        )
    for v in views:
        db.execute(
            text("INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),
            {"i": iid, "v": v},
        )
    for d in domains:
        db.execute(
            text("INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"),
            {"i": iid, "d": d},
        )
    for t in tasks:
        db.execute(
            text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),
            {"i": iid, "t": t},
        )
    return int(iid)


def get_instance(db: Session, iid: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM instance WHERE id=:id AND deleted_at IS NULL"), {"id": iid}
    ).mappings().first()
    return dict(row) if row else None


def get_dimensions(db: Session, iid: int) -> dict:
    def col(sql: str) -> list:
        return [r[0] for r in db.execute(text(sql), {"i": iid}).all()]

    return {
        "nodeLinks": col("SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"),
        "views": col("SELECT view_code FROM instance_view WHERE instance_id=:i"),
        "domains": col("SELECT domain_group FROM instance_domain WHERE instance_id=:i"),
        "tasks": col("SELECT task_code FROM instance_task WHERE instance_id=:i"),
    }


def search(db: Session, *, max_clearance: int, view_code: str | None, node_id: int | None,
           domain_group: str | None, task_code: str | None, q: str | None,
           review_status: str | None, lifecycle_state: str | None,
           document_id: int | None = None, version_id: int | None = None,
           limit: int, offset: int) -> tuple[list[dict], int]:
    where = ["i.classification <= :mc", "i.deleted_at IS NULL"]
    params: dict[str, Any] = {"mc": max_clearance}
    joins: list[str] = [
        "LEFT JOIN document_version dv ON dv.id=i.version_id",
        "LEFT JOIN document d ON d.id=dv.document_id",
    ]
    if document_id:
        where.append("dv.document_id=:did"); params["did"] = document_id
    if version_id:
        where.append("i.version_id=:vid"); params["vid"] = version_id
    if view_code:
        joins.append("JOIN instance_view iv ON iv.instance_id=i.id")
        where.append("iv.view_code=:vc"); params["vc"] = view_code
    if node_id:
        joins.append("JOIN instance_node_link il ON il.instance_id=i.id")
        where.append("il.ontology_node_id=:nid"); params["nid"] = node_id
    if domain_group:
        joins.append("JOIN instance_domain idm ON idm.instance_id=i.id")
        where.append("idm.domain_group=:dg"); params["dg"] = domain_group
    if task_code:
        joins.append("JOIN instance_task it ON it.instance_id=i.id")
        where.append("it.task_code=:tc"); params["tc"] = task_code
    if q:
        where.append("i.label LIKE :q"); params["q"] = f"%{q}%"
    if review_status:
        where.append("i.review_status=:rs"); params["rs"] = review_status
    if lifecycle_state:
        where.append("i.lifecycle_state=:ls"); params["ls"] = lifecycle_state
    wsql = " AND ".join(where)
    jsql = " ".join(dict.fromkeys(joins))  # 去重 join
    base = f"FROM instance i {jsql} WHERE {wsql}"
    total = db.execute(text(f"SELECT COUNT(DISTINCT i.id) {base}"), params).scalar_one()
    rows = db.execute(
        text(f"SELECT DISTINCT i.*, dv.document_id AS document_id, "
             f"d.title AS document_title {base} ORDER BY i.id LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total


def patch_dimensions(db: Session, iid: int, *, node_links: list[int] | None,
                     views: list[str] | None, domains: list[str] | None,
                     tasks: list[str] | None, classification: int | None,
                     label: str | None = None, label_en: str | None = None) -> None:
    if label is not None or label_en is not None:
        sets, params = [], {}
        if label is not None:
            sets.append("label=:lb"); params["lb"] = label
        if label_en is not None:
            sets.append("label_en=:lbe"); params["lbe"] = label_en
        sets.append("updated_at=:u"); params["u"] = _now(); params["i"] = iid
        db.execute(text(f"UPDATE instance SET {','.join(sets)} WHERE id=:i"), params)
    if classification is not None:
        db.execute(
            text("UPDATE instance SET classification=:c, updated_at=:u WHERE id=:i"),
            {"c": classification, "u": _now(), "i": iid},
        )
    for table, colname, values in (
        ("instance_node_link", "ontology_node_id", node_links),
        ("instance_view", "view_code", views),
        ("instance_domain", "domain_group", domains),
        ("instance_task", "task_code", tasks),
    ):
        if values is None:
            continue
        db.execute(text(f"DELETE FROM {table} WHERE instance_id=:i"), {"i": iid})
        for val in values:
            db.execute(
                text(f"INSERT OR IGNORE INTO {table}(instance_id,{colname}) VALUES(:i,:v)"),
                {"i": iid, "v": val},
            )


def evidence_chain(db: Session, iid: int) -> list[dict]:
    rows = db.execute(
        text(
            "SELECT e.*, p.text AS para_text, dv.version_no "
            "FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "
            "LEFT JOIN paragraph p ON p.id=e.paragraph_id "
            "LEFT JOIN document_version dv ON dv.id=p.version_id "
            "WHERE ie.instance_id=:i ORDER BY e.page_no, e.char_start"
        ),
        {"i": iid},
    ).mappings().all()
    return [dict(r) for r in rows]


def set_lifecycle_state(db: Session, iid: int, state: str) -> None:
    db.execute(
        text("UPDATE instance SET lifecycle_state=:s, updated_at=:u WHERE id=:i"),
        {"s": state, "u": _now(), "i": iid},
    )

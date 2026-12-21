"""语义网图构建纯函数：节点/边装配与单点邻居查询。

只依赖 db 与入参，无跨函数状态；供 graph_repo 调用，便于单测与复用。
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _json_loads(value: Any, default: Any) -> Any:
    try:
        return json.loads(value or "[]")
    except (ValueError, TypeError):
        return default


# ---------------- 节点装配 ----------------

def add_task_nodes(nodes: dict[str, dict], task_rows: list) -> dict[str, int]:
    task_ids: dict[str, int] = {}
    for r in task_rows:
        key = f"task:{r['task_code']}"
        if r.get("node_id"):
            task_ids[r["task_code"]] = int(r["node_id"])
        nodes[key] = {
            "id": key, "kind": "task", "refId": int(r["node_id"] or 0),
            "label": r["title_zh"] or r["title_en"], "labelEn": r["title_en"],
            "taskCode": r["task_code"], "parentCode": r["parent_code"],
            "layer": f"L{r['level']}", "dataGroup": "Task",
            "semanticRoles": _json_loads(r.get("semantic_roles_json"), []),
        }
    return task_ids


def add_task_hierarchy_edges(edges: list[dict], task_rows: list, task_ids: dict[str, int]) -> None:
    for code, parent in [(r["task_code"], r["parent_code"]) for r in task_rows]:
        if parent and parent in task_ids:
            edges.append({
                "source": f"task:{parent}", "target": f"task:{code}",
                "relation": "subtask_of", "type": "task_hierarchy",
            })


def add_ontology_nodes(nodes: dict[str, dict], onodes: list) -> None:
    for r in onodes:
        d = dict(r)
        key = f"o:{d['id']}"
        if key in nodes:
            continue
        nodes[key] = {
            "id": key, "kind": "ontology", "refId": d["id"],
            "label": d.get("label_zh") or d.get("code") or "", "labelEn": d.get("label_en"),
            "layer": d["layer"], "dataGroup": d.get("data_group"),
            "semanticRole": d.get("semantic_role"), "frozen": bool(d.get("frozen")),
        }


def add_ontology_edges(edges: list[dict], oedges: list) -> None:
    for e in oedges:
        edges.append({
            "source": f"o:{e['source_id']}", "target": f"o:{e['target_id']}",
            "relation": e["relation_code"], "type": "ontology",
            "implStatus": e["impl_status"],
        })


def add_task_foundation_edges(edges: list[dict], tmap: list,
                              task_ids: dict[str, int], nodes: dict[str, dict]) -> None:
    for r in tmap:
        src_code = (r[0] or "").replace("ART-", "")
        if src_code in task_ids and f"o:{r[2]}" in nodes:
            edges.append({
                "source": f"task:{src_code}", "target": f"o:{r[2]}",
                "relation": "maps_to_foundation", "type": "task_foundation",
            })


def add_instance_nodes(nodes: dict[str, dict], inst_rows: list, visible_inst: set[int]) -> None:
    for r in inst_rows:
        if r["id"] not in visible_inst:
            continue
        d = dict(r)
        key = f"i:{d['id']}"
        nodes[key] = {
            "id": key, "kind": "instance", "refId": d["id"], "label": d["label"],
            "layer": d.get("layer"), "sourceChannel": d["source_channel"],
            "confidence": d.get("confidence"), "lifecycleState": d.get("lifecycle_state"),
            "classification": d["classification"], "ontologyNodeId": d.get("ontology_node_id"),
            "documentId": d.get("document_id"), "documentTitle": d.get("document_title"),
            "versionNo": d.get("version_no"),
        }


def add_instance_edges(db: Session, edges: list[dict], nodes: dict[str, dict],
                       visible_inst: set[int], *, include_weak: bool = False) -> None:
    # 3) 实例 → 本体节点挂载边
    for r in db.execute(text("SELECT instance_id, ontology_node_id FROM instance_node_link")).all():
        iid, nid = r[0], r[1]
        if iid in visible_inst and f"o:{nid}" in nodes:
            edges.append({
                "source": f"i:{iid}", "target": f"o:{nid}",
                "relation": "belongs_to", "type": "instance_ontology",
            })
    # 4) 主本体归属边
    for key, n in list(nodes.items()):
        if n.get("kind") == "instance" and n.get("ontologyNodeId"):
            tk = f"o:{n['ontologyNodeId']}"
            if tk in nodes:
                edges.append({
                    "source": key, "target": tk,
                    "relation": "instance_of", "type": "instance_ontology",
                })
    # 4.1) 实例 → 任务领域本体节点边
    for r in db.execute(text("SELECT instance_id,task_code FROM instance_task")).all():
        iid, code = r[0], r[1]
        if iid in visible_inst and f"task:{code}" in nodes:
            edges.append({
                "source": f"i:{iid}", "target": f"task:{code}",
                "relation": "instance_of_task", "type": "instance_task",
            })
    # 4.2) 实例 ↔ 实例 共现语义边（精准度底座）
    # 默认只展示强信号（CO_PARAGRAPH/SAME_TASK）；弱信号 SAME_ONTOLOGY 数量大，
    # 仅在 include_weak=True 时展示，避免默认视图过密（精准度≠堆边数）。
    strong = ("CO_PARAGRAPH", "SAME_TASK")
    try:
        for r in db.execute(text(
            "SELECT source_id,target_id,relation_code,confidence FROM instance_relation"
        )).all():
            sid, tid, rel, conf = r[0], r[1], r[2], r[3]
            if not include_weak and rel not in strong:
                continue
            if sid in visible_inst and tid in visible_inst:
                edges.append({
                    "source": f"i:{sid}", "target": f"i:{tid}",
                    "relation": rel, "type": "instance_instance",
                    "confidence": conf,
                })
    except Exception:
        # 迁移未执行时降级：不阻断图谱
        pass


def add_term_nodes(nodes: dict[str, dict], edges: list[dict], term_rows: list) -> None:
    for tid, canonical, dom, nid in term_rows:
        tkey = f"t:{tid}"
        nodes[tkey] = {
            "id": tkey, "kind": "term", "refId": tid, "label": canonical,
            "domain": dom,
        }
        if f"o:{nid}" in nodes:
            edges.append({
                "source": tkey, "target": f"o:{nid}",
                "relation": "realizes", "type": "term_ontology",
            })


def dedupe_edges(edges: list[dict]) -> list[dict]:
    seen, uniq = set(), []
    for e in edges:
        sig = (e["source"], e["target"], e["relation"], e["type"])
        if sig not in seen:
            seen.add(sig); uniq.append(e)
    return uniq


# ---------------- 单点邻居 ----------------

def task_neighbors(db: Session, ref_id: int, detail: dict) -> list[str]:
    row = db.execute(text(
        "SELECT t.task_code,t.parent_code,t.level,t.title_zh,t.title_en,t.semantic_roles_json,"
        "t.foundation_group,t.source_doc,t.source_page "
        "FROM domain_ontology_task t JOIN ontology_node n ON n.code='ART-'||t.task_code "
        "WHERE n.id=:id"
    ), {"id": ref_id}).mappings().first()
    if not row:
        row = db.execute(text(
            "SELECT task_code,parent_code,level,title_zh,title_en,semantic_roles_json,"
            "foundation_group,source_doc,source_page FROM domain_ontology_task WHERE task_code=:c"
        ), {"c": str(ref_id)}).mappings().first()
    if not row:
        return []
    d = dict(row)
    code = d["task_code"]
    detail.update({
        "label": d["title_zh"] or d["title_en"], "labelEn": d["title_en"],
        "taskCode": code, "parentCode": d.get("parent_code"), "level": d["level"],
        "semanticRoles": _json_loads(d.get("semantic_roles_json"), []),
        "foundationGroup": d.get("foundation_group"),
        "sourceDoc": d.get("source_doc"), "sourcePage": d.get("source_page"),
    })
    nids: list[str] = []
    if d.get("parent_code"):
        nids.append(f"task:{d['parent_code']}")
    for r in db.execute(text(
        "SELECT task_code FROM domain_ontology_task WHERE parent_code=:c ORDER BY task_code"
    ), {"c": code}).all():
        nids.append(f"task:{r[0]}")
    for r in db.execute(text(
        "SELECT n.id FROM ontology_node n JOIN ontology_edge e ON e.target_id=n.id "
        "WHERE e.source_id=:id AND e.relation_code='TASK_FOUNDATION'"
    ), {"id": ref_id}).all():
        nids.append(f"o:{r[0]}")
    for r in db.execute(text(
        "SELECT instance_id FROM instance_task WHERE task_code=:c"
    ), {"c": code}).all():
        nids.append(f"i:{r[0]}")
    return list(dict.fromkeys(nids))


def instance_neighbors(db: Session, ref_id: int, max_clearance: int, detail: dict) -> list[str]:
    row = db.execute(
        text("SELECT * FROM instance WHERE id=:id AND classification <= :mc"),
        {"id": ref_id, "mc": max_clearance},
    ).mappings().first()
    if not row:
        return []
    d = dict(row)
    detail.update({
        "label": d["label"], "layer": d.get("layer"),
        "sourceChannel": d["source_channel"], "confidence": d.get("confidence"),
        "lifecycleState": d.get("lifecycle_state"),
    })
    neighbor_ids = [f"o:{r[0]}" for r in db.execute(
        text("SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": ref_id}
    ).all()]
    detail["evidence"] = [dict(r) for r in db.execute(
        text("SELECT e.quote, e.page_no, e.char_start, e.char_end, p.text AS para_text "
             "FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "
             "LEFT JOIN paragraph p ON p.id=e.paragraph_id WHERE ie.instance_id=:i "
             "ORDER BY e.page_no LIMIT 20"), {"i": ref_id}
    ).mappings().all()]
    return neighbor_ids


def term_neighbors(db: Session, ref_id: int, detail: dict) -> list[str]:
    row = db.execute(text("SELECT * FROM term WHERE id=:id"), {"id": ref_id}).mappings().first()
    if not row:
        return []
    d = dict(row)
    detail.update({"label": d["canonical"], "definition": d.get("definition"), "domain": d.get("domain")})
    return [f"o:{r[0]}" for r in db.execute(
        text("SELECT ontology_node_id FROM term_ontology_link WHERE term_id=:t"), {"t": ref_id}
    ).all()]


def ontology_neighbors(db: Session, ref_id: int, max_clearance: int, detail: dict) -> list[str]:
    row = db.execute(text("SELECT * FROM ontology_node WHERE id=:id"), {"id": ref_id}).mappings().first()
    if not row:
        return []
    d = dict(row)
    detail.update({
        "label": d.get("label_zh"), "labelEn": d.get("label_en"),
        "layer": d["layer"], "dataGroup": d.get("data_group"),
        "definition": d.get("definition"),
    })
    nids: list[str] = []
    for r in db.execute(
        text("SELECT source_id,target_id FROM ontology_edge WHERE source_id=:id OR target_id=:id"),
        {"id": ref_id},
    ).all():
        nids.append(f"o:{r[1] if r[0] == ref_id else r[0]}")
    for r in db.execute(
        text("SELECT instance_id FROM instance_node_link WHERE ontology_node_id=:id"), {"id": ref_id}
    ).all():
        nids.append(f"i:{r[0]}")
    for r in db.execute(
        text("SELECT id FROM instance WHERE ontology_node_id=:id AND classification <= :mc"),
        {"id": ref_id, "mc": max_clearance},
    ).all():
        nids.append(f"i:{r[0]}")
    for r in db.execute(
        text("SELECT term_id FROM term_ontology_link WHERE ontology_node_id=:id"), {"id": ref_id}
    ).all():
        nids.append(f"t:{r[0]}")
    return list(dict.fromkeys(nids))

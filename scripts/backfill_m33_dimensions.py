"""回填 M33 真实案例已入库实例的版本归属与任务维（基于真实证据段落推断，写审计）。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from sqlalchemy import text
from app.db.session import SessionLocal
from app.domain.services import audit_service, domain_ontology_service

db = SessionLocal()
rows = db.execute(text(
    "SELECT i.id,i.result_id,er.job_id FROM instance i "
    "LEFT JOIN extraction_result er ON er.id=i.result_id WHERE i.version_id IS NULL"
)).all()
known = [r[0] for r in db.execute(text("SELECT task_code FROM domain_ontology_task")).all()]
fixed_v = fixed_t = 0
for iid, rid, jid in rows:
    vid = None
    if jid:
        r = db.execute(text("SELECT version_id FROM extraction_job WHERE id=:j"), {"j": jid}).first()
        if r and r[0]:
            vid = int(r[0])
    if vid:
        db.execute(text("UPDATE instance SET version_id=:v WHERE id=:i"), {"v": vid, "i": iid})
        fixed_v += 1
    # 从证据段落前序 ART 标题推断任务码
    r = db.execute(text(
        "SELECT p.id,p.version_id FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "
        "WHERE e.instance_id=:i ORDER BY p.id LIMIT 1"), {"i": iid}
    ).first()
    if not r:
        continue
    pid, pvid = int(r[0]), int(r[1])
    paras = db.execute(text(
        "SELECT p.text FROM paragraph p WHERE p.version_id=:v AND p.id<=:pid "
        "AND p.text LIKE '%ART %' ORDER BY p.id DESC LIMIT 40"
    ), {"v": pvid, "pid": pid}).all()
    task_code = None
    for (txt,) in paras:
        m = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", txt or "")
        if not m:
            continue
        code = m.group(1)
        matches = [k for k in known if code == k or code.startswith(k + ".")]
        if matches:
            task_code = max(matches, key=len)
            break
    if task_code:
        db.execute(text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),
                   {"i": iid, "t": task_code})
        fixed_t += 1
        # 补任务对应的领域视图与领域组归属
        trow = db.execute(text(
            "SELECT n.id,t.semantic_roles_json FROM domain_ontology_task t "
            "LEFT JOIN ontology_node n ON n.code='ART-'||t.task_code WHERE t.task_code=:c"
        ), {"c": task_code}).first()
        if trow:
            if trow[0] and not db.execute(text(
                "SELECT 1 FROM instance_node_link WHERE instance_id=:i AND ontology_node_id=:n"),
                {"i": iid, "n": int(trow[0])}).first():
                db.execute(text(
                    "INSERT OR IGNORE INTO instance_node_link(instance_id,ontology_node_id) VALUES(:i,:n)"),
                    {"i": iid, "n": int(trow[0])})
            for v in domain_ontology_service.role_views(json.loads(trow[1] or "[]")):
                db.execute(text("INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"),
                           {"i": iid, "v": v})
            for (g,) in db.execute(text(
                "SELECT DISTINCT foundation_group FROM domain_task_element "
                "WHERE task_code=:c AND foundation_group IS NOT NULL"), {"c": task_code}).all():
                db.execute(text(
                    "INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"),
                    {"i": iid, "d": g})
db.commit()
audit_service.record(db, 1, "system", "m33_dimension_backfill", "instance",
                     after={"versionFixed": fixed_v, "taskFixed": fixed_t})
db.commit()
print(json.dumps({"versionFixed": fixed_v, "taskFixed": fixed_t}, ensure_ascii=False))
db.close()

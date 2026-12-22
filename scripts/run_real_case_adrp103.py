"""M33 真实案例端到端走查：ADRP 1-03（文档 1）按系统流程真实引接。

全部通过真实 HTTP API 执行：
1. 画像确认 PUT /api/v1/documents/1/profile
2. 创建抽取任务 POST /api/v1/extraction/jobs（Idempotency-Key）
3. 轮询任务状态与进度
4. 拉取抽取结果并统计符合率、六类要素、DM2 数据组分布
5. 按高置信且 conforms 的真实候选逐条复核采纳（decision=approve），写入正式实例
6. 输出系统各功能反馈核验报告
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.security import create_access_token

BASE = "http://127.0.0.1:8765"
DOC_ID = 1
VERSION_ID = 1
OUT = ROOT / "data_sources" / "dod" / "case_adrp103_report.json"


def token() -> str:
    c = sqlite3.connect(str(ROOT / "backend" / "data" / "kg_real.db"))
    row = c.execute("SELECT id,username,role,max_clearance FROM users WHERE active=1 ORDER BY id LIMIT 1").fetchone()
    c.close()
    return create_access_token(row[0], row[1], row[2], row[3])


TOKEN = token()


def call(method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:
    hdr = {"Authorization": "Bearer " + TOKEN}
    if body is not None:
        hdr["Content-Type"] = "application/json"
    if headers:
        hdr.update(headers)
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers=hdr)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path} -> {e.code}: {e.read().decode()[:600]}")


def main() -> None:
    started = time.time()
    # 1) 画像确认
    profile = call("PUT", f"/api/v1/documents/{DOC_ID}/profile", {
        "docNo": "ADRP 1-03", "issuingOrg": "US Army",
        "domainTags": ["movement and maneuver", "warfighting function"],
        "businessTypes": [], "levelTags": ["doctrine"],
        "classification": 0, "confirm": True,
    })
    print("1) profile confirmed:", profile.get("data", {}).get("profile_status"), flush=True)

    # 2) 创建抽取任务
    job = call("POST", "/api/v1/extraction/jobs",
               {"documentId": DOC_ID, "versionId": VERSION_ID},
               headers={"Idempotency-Key": "m33-adrp103-real-case-v1"})["data"]
    jid = job["id"]
    print("2) job created:", jid, job["status"], flush=True)

    # 3) 轮询
    while True:
        st = call("GET", f"/api/v1/extraction/jobs/{jid}")["data"]
        if st["status"] in ("completed", "failed", "done"):
            break
        time.sleep(2)
    print("3) job finished:", st["status"], st.get("progress_json"), "in %.1fs" % (time.time() - started), flush=True)
    if st["status"] == "failed":
        raise RuntimeError("抽取任务失败")

    # 4) 结果统计（直接读库，避免分页遗漏）
    c = sqlite3.connect(str(ROOT / "backend" / "data" / "kg_real.db"))
    total = c.execute("SELECT COUNT(*) FROM extraction_result WHERE job_id=?", (jid,)).fetchone()[0]
    conforms = c.execute("SELECT COUNT(*) FROM extraction_result WHERE job_id=? AND conforms=1", (jid,)).fetchone()[0]
    by_type = dict(c.execute(
        "SELECT json_extract(payload_json,'$.elementType'),COUNT(*) FROM extraction_result WHERE job_id=? GROUP BY 1", (jid,)
    ).fetchall())
    by_group = dict(c.execute(
        "SELECT json_extract(payload_json,'$.dm2Group'),COUNT(*) FROM extraction_result WHERE job_id=? GROUP BY 1 ORDER BY 2 DESC", (jid,)
    ).fetchall())
    review_pending = c.execute(
        "SELECT COUNT(*) FROM review_queue WHERE target_type='extraction_result' AND status='pending'"
    ).fetchone()[0]
    print("4) results:", total, "conforms:", conforms, "types:", by_type, "review pending:", review_pending, flush=True)
    print("   groups:", by_group, flush=True)

    # 5) 复核采纳：按六类要素与 DM2 数据组分层抽样真实高置信候选，全部走真实 decision API
    candidates = c.execute(
        "SELECT id,confidence,conforms,json_extract(payload_json,'$.elementType'),"
        "json_extract(payload_json,'$.dm2Group'),json_extract(payload_json,'$.label') "
        "FROM extraction_result WHERE job_id=? AND conforms=1 "
        "AND COALESCE(json_extract(payload_json,'$.needs_review'),0)=0 "
        "ORDER BY confidence DESC", (jid,)
    ).fetchall()
    picked: list[tuple] = []
    seen_key: Counter = Counter()
    for r in candidates:
        key = (r[3], r[4])
        if seen_key[key] < 12:
            seen_key[key] += 1
            picked.append(r)
        if len(picked) >= 120:
            break
    c.close()
    approved = 0
    failed = []
    for rid, conf, cf, et, grp, lbl in picked:
        try:
            res = call("POST", f"/api/v1/review/extraction_result/{rid}/decision",
                       {"decision": "approved", "note": "M33 真实案例分层采纳"})
            if res.get("code") == 0:
                approved += 1
        except Exception as e:
            failed.append([rid, str(e)[:200]])
    print("5) approved:", approved, "of", len(picked), "failed:", len(failed), flush=True)
    if failed:
        print("   sample failures:", failed[:5], flush=True)

    # 6) 系统功能反馈核验
    c = sqlite3.connect(str(ROOT / "backend" / "data" / "kg_real.db"))
    counts = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in [
        "instance", "evidence", "instance_evidence", "instance_node_link",
        "instance_domain", "instance_view", "review_queue", "audit_log",
    ]}
    instance_types = dict(c.execute(
        "SELECT element_type,COUNT(*) FROM instance WHERE deleted_at IS NULL GROUP BY 1"
    ).fetchall())
    instance_groups = dict(c.execute(
        "SELECT d.domain_group,COUNT(*) FROM instance_domain d JOIN instance i ON i.id=d.instance_id "
        "WHERE i.deleted_at IS NULL GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall())
    c.close()
    api_checks = {}
    for name, path in [
        ("graph", "/api/v1/graph?maxNodes=800&showWeak=false"),
        ("metrics", "/api/v1/ops/metrics"),
        ("documents", "/api/v1/documents"),
        ("standardTermStats", "/api/v1/standard-terminology/stats"),
        ("standardTermRelations", "/api/v1/standard-terminology/relations"),
        ("reviewQueue", "/api/v1/review/queue?limit=5"),
        ("acceptance", "/api/v1/acceptance/report"),
        ("views", "/api/v1/views"),
        ("instances", "/api/v1/instances?limit=5"),
    ]:
        try:
            r = call("GET", path)
            d = r.get("data")
            if isinstance(d, list):
                api_checks[name] = {"ok": True, "count": len(d)}
            elif isinstance(d, dict):
                api_checks[name] = {"ok": True, "keys": list(d.keys())[:8],
                                    "nodes": len(d.get("nodes", [])), "edges": len(d.get("edges", []))}
            else:
                api_checks[name] = {"ok": True}
        except Exception as e:
            api_checks[name] = {"ok": False, "error": str(e)[:200]}

    report = {
        "documentId": DOC_ID, "versionId": VERSION_ID, "jobId": jid,
        "elapsedSec": round(time.time() - started, 1),
        "extraction": {"total": total, "conforms": conforms, "byElementType": by_type,
                       "byDm2Group": by_group, "reviewPending": review_pending},
        "promotion": {"picked": len(picked), "approved": approved, "failed": failed[:10]},
        "dbCounts": counts, "instanceTypes": instance_types, "instanceGroups": instance_groups,
        "apiChecks": api_checks,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("6) report:", json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()

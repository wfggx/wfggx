"""M8 灌数编排：把一份条令文本走完八段主链路（导入→解析→画像→对齐→抽取→闸门→复核→发布）。

用法（需先启动服务）：
    python scripts/ingest_doctrine.py --file scripts/sample_doctrine.txt \
        --title "联合作战条令样例" --classification 1 --base http://127.0.0.1:8765/api/v1

幂等：以 --key 为前缀生成各段 Idempotency-Key，重复执行同批次不产生重复数据。
发布：闸门通过候选自动入复核队列；本脚本对 approved 候选执行复核采纳 + 生命周期发布。
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

try:
    import httpx
except ImportError:
    print("需要 httpx: python -m pip install httpx")
    raise SystemExit(1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--title", default="条令灌数样例")
    ap.add_argument("--classification", type=int, default=1)
    ap.add_argument("--base", default="http://127.0.0.1:8765/api/v1")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", default="Admin@12345")
    ap.add_argument("--key", default=None, help="批次幂等键前缀；默认按文件哈希生成")
    ap.add_argument("--auto-review", action="store_true", default=True,
                    help="自动复核采纳闸门通过候选（默认开启）")
    args = ap.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"文件不存在: {path}")
        return 1
    content = path.read_bytes()
    key = args.key or "ingest-" + hashlib.sha256(content).hexdigest()[:12]

    c = httpx.Client(base_url=args.base, timeout=90)
    r = c.post("/auth/login", json={"username": args.user, "password": args.password})
    if r.status_code != 200:
        print("登录失败", r.text[:200]); return 1
    tok = r.json()["data"]["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    def step(name: str, label: str):
        print(f"[{label}] {name}")

    # 段1 导入
    step("文档导入", "1/8")
    r = c.post("/documents",
               data={"classification": str(args.classification), "title": args.title},
               files={"file": (path.name, content, "text/plain")},
               headers={**h, "Idempotency-Key": f"{key}-import"})
    if r.status_code != 200:
        print("导入失败", r.text[:200]); return 1
    d = r.json()["data"]
    did, vid = d["documentId"], d["versionId"]
    print(f"  document_id={did} version_id={vid} idempotent={d.get('idempotent')}")

    # 段2 解析
    step("解析分段", "2/8")
    r = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},
               headers={**h, "Idempotency-Key": f"{key}-parse"})
    print("  ", r.status_code, r.json().get("message"))

    # 段3 画像确认（门禁）
    step("画像确认", "3/8")
    r = c.put(f"/documents/{did}/profile", json={
        "classification": args.classification, "confirm": True,
        "domainTags": ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"],
    }, headers=h)
    if r.status_code != 200:
        print("画像确认失败", r.text[:200]); return 1

    # 段4 术语对齐 + 裁决
    step("术语对齐", "4/8")
    r = c.post(f"/documents/{did}/term-alignment/analyze",
               headers={**h, "Idempotency-Key": f"{key}-align"})
    align = r.json().get("data", {})
    print("  对齐候选:", align.get("total"), "分布:", align.get("distribution"))
    r = c.get(f"/documents/{did}/term-alignment", headers=h)
    cands = r.json().get("data", {}).get("items", [])
    decided = 0
    for cand in cands:
        if cand.get("decision") == "pending":
            dr = c.post(f"/term-alignment/{cand['id']}/decision",
                        json={"decision": "approved", "note": "灌数自动裁决"}, headers=h)
            decided += 1 if dr.status_code == 200 else 0
    print(f"  已裁决 {decided}/{len(cands)}")

    # 段5+6 抽取 + 证据闸门
    step("要素抽取与闸门", "5-6/8")
    r = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},
               headers={**h, "Idempotency-Key": f"{key}-extract"})
    if r.status_code != 202:
        print("抽取失败", r.text[:200]); return 1
    jid = r.json()["data"]["id"]
    r = c.get(f"/extraction/jobs/{jid}/results?conforms=1", headers=h)
    results = r.json().get("data", {}).get("items", [])
    print(f"  闸门通过候选 {len(results)}")

    # 段7 复核采纳
    step("人工复核(自动)", "7/8")
    approved = 0
    if args.auto_review:
        r = c.get("/review/queue", headers=h)
        queue = r.json().get("data", {}).get("items", [])
        targets = [q for q in queue
                   if q.get("targetType") == "extraction_result"
                   and q.get("status") == "pending"]
        for q in targets:
            dr = c.post(f"/review/extraction_result/{q['targetId']}/decision",
                        json={"decision": "approved", "note": "灌数自动复核"}, headers=h)
            if dr.status_code == 200:
                approved += 1
    print(f"  复核采纳 {approved}")

    # 段7b 归属校正（四维归属属于 M4 人工工作台；灌数时按画像回填领域/任务，补齐四维）
    step("四维归属校正", "7b/8")
    r = c.get(f"/documents/{did}/profile", headers=h)
    prof = r.json().get("data", {}) or {}
    domains = prof.get("domainTags") or []
    tasks = prof.get("businessTypes") or []
    curated = 0
    r = c.get(f"/instances?limit=200", headers=h)
    for inst in r.json().get("data", {}).get("items", []):
        if inst.get("reviewStatus") != "approved":
            continue
        iid = inst["id"]
        patch = {}
        # 节点维（有 ontologyNodeId 即补 nodeLinks）
        if inst.get("ontologyNodeId"):
            patch["nodeLinks"] = [inst["ontologyNodeId"]]
        # 视图维：用实例已投影视图，缺省挂 AV-1
        vr = c.get(f"/instances/{iid}", headers=h)
        views = (vr.json().get("data", {}) or {}).get("views") or ["AV-1"]
        patch["views"] = views
        patch["domains"] = domains or ["未分类"]
        patch["tasks"] = tasks or ["未分类"]
        pr = c.patch(f"/instances/{iid}", json=patch, headers=h)
        curated += 1 if pr.status_code == 200 else 0
    print(f"  归属校正 {curated}")

    # 段8 发布确认
    step("采纳发布", "8/8")
    r = c.get("/instances?reviewStatus=approved&limit=200", headers=h)
    instances = r.json().get("data", {}).get("items", [])
    published = 0
    for inst in instances:
        if inst.get("lifecycleState") != "approved":
            pr = c.post("/lifecycle/publish", json={
                "targetType": "instance", "targetId": inst["id"],
            }, headers=h)
            if pr.status_code == 200:
                published += 1
    print(f"  发布实例 {published}")

    # 验收报告
    step("验收门禁", "Go/No-Go")
    r = c.get("/acceptance/report", headers=h)
    rep = r.json().get("data", {})
    print(f"  {rep.get('goNoGo')}  {rep.get('passed')}/{rep.get('total')} 项通过")
    for chk in rep.get("checks", []):
        print(f"    {'OK ' if chk['passed'] else 'NO '} {chk['name']}: {chk['detail'][:90]}")

    return 0 if rep.get("passed", 0) >= 5 else 2


if __name__ == "__main__":
    raise SystemExit(main())

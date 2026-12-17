"""M4/M5 端到端冒烟：入库->抽取->复核提升实例->四维归属->生命周期发布->视图投影。

覆盖：
- review queue 排序/密级过滤、decision(approved 提升 instance + 审计)
- instance 组合检索/详情/证据链/PATCH 归属
- lifecycle upsert 7态/非法迁移422/publish 一致性门禁
- viewpoints 8 / views 52 / 视图 rows(gap 三件套)
"""
import uuid

import httpx

BASE = "http://127.0.0.1:8765/api/v1"
RK = uuid.uuid4().hex[:10]  # 每次运行唯一，避免命中历史幂等缓存
c = httpx.Client(base_url=BASE, timeout=90)
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name} | {detail}")


def body(r):
    try:
        return r.json()
    except Exception:
        return {"raw": r.text[:200]}


print("=== M4/M5 端到端冒烟 ===")

# 1. 登录
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
check("登录", r.status_code == 200, body(r))
tok = body(r)["data"]["access_token"]
h = {"Authorization": f"Bearer {tok}"}

# 2. 造数据：导入->解析->画像->抽取
sample = """===== PAGE 1 =====

联合部队指挥官应当统一指挥所属部队，并与火力支援中心协调行动。

===== PAGE 2 =====

交战规则由上级制定，禁止擅自交战。
"""
r = c.post("/documents", data={"classification": "1", "title": "M4M5测试条令"},
           files={"file": ("d.txt", sample.encode(), "text/plain")},
           headers={**h, "Idempotency-Key": f"m45-import-{RK}"})
check("导入文档", r.status_code == 200, body(r))
did = body(r)["data"]["documentId"]
vid = body(r)["data"]["versionId"]
r = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},
           headers={**h, "Idempotency-Key": f"m45-parse-{RK}"})
check("解析分段", r.status_code == 200, body(r))
r = c.put(f"/documents/{did}/profile", json={
    "classification": 1, "confirm": True,
    "domainTags": ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"]
}, headers=h)
check("画像确认", r.status_code == 200, body(r))
r = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},
           headers={**h, "Idempotency-Key": f"m45-extract-{RK}"})
check("创建抽取任务", r.status_code == 202, body(r))
jid = body(r)["data"]["id"]
r = c.get(f"/extraction/jobs/{jid}/results?conforms=1", headers=h)
res = body(r).get("data", {})
conf_items = res.get("items", [])
check("有闸门通过候选", len(conf_items) > 0, res)
if not conf_items:
    print("!! 无 conforms 候选，后续提升测试跳过")
    raise SystemExit(1)
result_id = conf_items[0]["id"]

# 3. 复核队列（自动入队：抽取时 conforms 候选进队列？需确认；否则手动验证决策端点）
r = c.get("/review/queue?status=pending&limit=100", headers=h)
q = body(r).get("data", {})
print("  复核队列总数:", q.get("total"))
check("复核队列可查", r.status_code == 200, body(r))
# 若队列为空，直接对 result 决策（decide 要求队列存在）——这里应已有自动入队
queue_items = q.get("items", [])
# 只认本次抽取产生的候选（按 result id 匹配），避免命中历史已处理项导致 409
own_result_ids = {it["id"] for it in conf_items}
extraction_q = [it for it in queue_items
                if it.get("targetType") == "extraction_result"
                and it.get("targetId") in own_result_ids
                and it.get("status") == "pending"]
check("抽取候选已入复核队列", len(extraction_q) > 0, queue_items[:3])

# 4. 复核决策：approved 提升为正式实例
target = extraction_q[0]["targetId"] if extraction_q else conf_items[0]["id"]
r = c.post(f"/review/extraction_result/{target}/decision",
           json={"decision": "approved", "note": "冒烟测试采纳"}, headers=h)
check("复核决策approved", r.status_code == 200, body(r))
dec = body(r).get("data", {})
iid = dec.get("instance_id")
check("提升到正式实例", bool(iid), body(r))
if iid:
    check("决策返回instance_id", isinstance(iid, int), iid)

# 5. 实例详情（四维归属）
r = c.get(f"/instances/{iid}", headers=h) if iid else None
if r:
    inst = body(r).get("data", {})
    check("实例详情可查", r.status_code == 200, body(r))
    check("实例含本体维", bool(inst.get("ontologyNodeId")), inst)
    check("实例含证据维(nodeLinks)", "nodeLinks" in inst, inst.keys())
    check("四维字段齐全", all(k in inst for k in ("nodeLinks", "views", "domains", "tasks")), inst.keys())
    print("  实例态:", inst.get("lifecycleState"), "本体节点:", inst.get("ontologyNodeId"))

# 6. 证据链
r = c.get(f"/instances/{iid}/evidence", headers=h) if iid else None
if r:
    check("证据链可查", r.status_code == 200 and isinstance(body(r).get("data"), list), body(r))

# 7. 实例组合检索（四维交叉 + 密级）
r = c.get("/instances", params={"q": "联合", "page": 1, "limit": 10}, headers=h)
check("实例组合检索", r.status_code == 200 and body(r)["data"]["total"] >= 0, body(r))
r = c.get("/instances", params={"viewCode": "AV-1"}, headers=h)
check("视图维交叉筛选", r.status_code == 200, body(r))

# 8. PATCH 归属（人工覆盖写审计）
if iid:
    r = c.patch(f"/instances/{iid}", json={
        "views": ["AV-1"], "domains": ["陆域"], "tasks": ["T-01"]
    }, headers=h)
    check("PATCH四维归属", r.status_code == 200, body(r))
    r = c.get(f"/instances/{iid}", headers=h)
    inst2 = body(r).get("data", {})
    check("视图归属已写入", "AV-1" in inst2.get("views", []), inst2.get("views"))
    check("领域归属已写入", "陆域" in inst2.get("domains", []), inst2.get("domains"))

# 9. 生命周期 upsert（7态）
r = c.put("/lifecycle", json={
    "targetType": "instance", "targetId": iid, "knowledgeStatus": "approved"
} if iid else {"targetType": "instance", "targetId": 99999, "knowledgeStatus": "approved"}, headers=h)
check("生命周期upsert(approved)", r.status_code == 200, body(r))
if iid:
    r = c.get("/lifecycle", params={"targetType": "instance", "targetId": iid}, headers=h)
    check("生命周期查询", r.status_code == 200 and body(r)["data"]["knowledgeStatus"] == "approved", body(r))
    check("发布态写publishedAt", bool(body(r)["data"].get("publishedAt")), body(r)["data"])

# 10. 非法迁移 422（retracted -> approved 直接跳）
r = c.put("/lifecycle", json={
    "targetType": "test_target", "targetId": 1, "knowledgeStatus": "retracted"
}, headers=h)
check("写入retracted态", r.status_code in (200, 400, 422), body(r))
r = c.put("/lifecycle", json={
    "targetType": "test_target", "targetId": 1, "knowledgeStatus": "approved"
}, headers=h)
check("终态跳approved被拒(422)", r.status_code == 422, body(r))

# 11. 发布门禁：一致性检查（approved 实例应通过；无证据实例应被拒）
if iid:
    r = c.post("/lifecycle/publish", json={"targetType": "instance", "targetId": iid, "note": "冒烟发布"}, headers=h)
    check("实例发布通过一致性检查", r.status_code == 200, body(r))
# 造一个无证据实例：直接插库模拟，再发布应被拒
import sqlite3
conn = sqlite3.connect("data/kg.db")
fake = conn.execute(
    "INSERT INTO instance(ontology_node_id,label,source_channel,review_status,classification,"
    "lifecycle_state,created_at,updated_at) VALUES(1,'无证据测试','manual','approved',0,'candidate',datetime('now'),datetime('now'))"
).lastrowid
conn.commit(); conn.close()
r = c.put("/lifecycle", json={"targetType": "instance", "targetId": fake, "knowledgeStatus": "candidate"}, headers=h)
r = c.post("/lifecycle/publish", json={"targetType": "instance", "targetId": fake}, headers=h)
check("无证据实例发布被拒(422)", r.status_code == 422, body(r))
viol = body(r).get("data", {}).get("violations", [])
check("违规含C10一致性编号", any(v.get("rule") == "C10" for v in viol), viol)

# 12. 视角/视图
r = c.get("/viewpoints", headers=h)
vps = body(r).get("data", [])
check("8视角列表", r.status_code == 200 and len(vps) == 8, f"count={len(vps) if isinstance(vps,list) else vps}")
r = c.get("/views", headers=h)
views = body(r).get("data", [])
check("52视图列表", r.status_code == 200 and len(views) == 52, f"count={len(views) if isinstance(views,list) else views}")
r = c.get("/views", params={"coverage": "gap"}, headers=h)
gaps = body(r).get("data", [])
check("21个gap视图", len(gaps) == 21, f"count={len(gaps)}")
# gap 视图 rows 返回三件套
gap_code = gaps[0]["code"] if gaps else "AV-1"
r = c.get(f"/views/{gap_code}/rows", headers=h)
rows_data = body(r).get("data", {})
check("gap视图rows为空", r.status_code == 200 and rows_data.get("rows") == [], body(r))
gn = rows_data.get("gapNotice") or {}
check("gap三件套齐全", all(k in gn for k in ("whyGap", "needSource", "related")), gn)
# data 视图 rows（可能有投影实例）
r = c.get("/views/AV-1/rows", headers=h)
check("视图投影rows可查", r.status_code == 200 and "rows" in body(r).get("data", {}), body(r))

# 13. 密级过滤：低密级用户看不到高密级实例
low_user = f"low_clear_{RK}"
r = c.post("/auth/users", json={
    "username": low_user, "displayName": "低密级用户", "password": "Low@12345",
    "role": "analyst", "maxClearance": 0
}, headers=h)
check("创建低密级用户", r.status_code == 200, body(r))
r = c.post("/auth/login", json={"username": low_user, "password": "Low@12345"})
low_h = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}
# 实例密级1，低密级(max=0)详情应被拒403
r = c.get(f"/instances/{conf_items[0].get('id', 1)}", headers=low_h)
# 用真实提升的实例 id
r = c.get("/instances", headers=h)
all_inst = body(r).get("data", {}).get("items", [])
if all_inst:
    iid = all_inst[0]["id"]
    r_high = c.get(f"/instances/{iid}", headers=h)
    r_low = c.get(f"/instances/{iid}", headers=low_h)
    check("高密级用户可见实例", r_high.status_code == 200, body(r_high))
    check("低密级用户越权被拒(403)", r_low.status_code == 403, body(r_low))
else:
    check("存在可查实例", False, "无实例")

print(f"\n=== 结果: {passed} PASS / {failed} FAIL ===")
raise SystemExit(0 if failed == 0 else 1)

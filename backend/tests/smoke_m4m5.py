"""M4/M5 端到端冒烟：入库->抽取->复核提升实例->四维归属->生命周期发布->视图投影。

覆盖：
- review queue 排序/密级过滤、decision(approved 提升 instance + 审计)
- instance 组合检索/详情/证据链/PATCH 归属
- lifecycle upsert 7态/非法迁移422/publish 一致性门禁
- viewpoints 8 / views 52 / 视图 rows(gap 三件套)
"""
import uuid  # 引入 uuid：提供本模块所需的基础能力

import httpx  # 引入 httpx：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
RK = uuid.uuid4().hex[:10]  # 每次运行唯一，避免命中历史幂等缓存
c = httpx.Client(base_url=BASE, timeout=90) # 调用 Client：执行对应业务步骤
passed = failed = 0 # 设定 passed：保存当前步骤处理结果


def check(name, cond, detail=""):  # 定义 check：名称
    global passed, failed # 按业务契约完成当前步骤处理
    if cond:  # 条件判定：cond:，命中后进入对应处理分支
        passed += 1 # 传入 passed + 参数
        print(f"  [PASS] {name}")  # 执行调用：名称
    else:  # 兜底分支：上述条件均未命中时执行
        failed += 1 # 传入 failed + 参数
        print(f"  [FAIL] {name} | {detail}")  # 执行调用：名称


def body(r):  # 定义 body：请求体
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return r.json() # 调用 json：执行对应业务步骤
    except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return {"raw": r.text[:200]} # 返回当前计算或渲染结果


print("=== M4/M5 端到端冒烟 ===") # 传入 print(" 参数

# 1. 登录
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
check("登录", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
tok = body(r)["data"]["access_token"]  # 设定 tok：请求体
h = {"Authorization": f"Bearer {tok}"} # 设定 h：保存当前步骤处理结果

# 2. 造数据：导入->解析->画像->抽取
sample = """===== PAGE 1 =====

联合部队指挥官应当统一指挥所属部队，并与火力支援中心协调行动。

===== PAGE 2 =====

交战规则由上级制定，禁止擅自交战。
"""
r = c.post("/documents", data={"classification": "1", "title": "M4M5测试条令"},  # 设定 r：密级、标题
           files={"file": ("d.txt", sample.encode(), "text/plain")}, # 调用 encode：执行对应业务步骤
           headers={**h, "Idempotency-Key": f"m45-import-{RK}"})  # 设定 请求头：请求头
check("导入文档", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
did = body(r)["data"]["documentId"]  # 设定 did：文档标识、请求体
vid = body(r)["data"]["versionId"]  # 设定 vid：版本标识、请求体
r = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},  # 设定 r：版本归属
           headers={**h, "Idempotency-Key": f"m45-parse-{RK}"})  # 设定 请求头：请求头
check("解析分段", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
r = c.put(f"/documents/{did}/profile", json={ # 调用 put：执行对应业务步骤
    "classification": 1, "confirm": True,  # 处理密级
    "domainTags": ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"] # 映射 domainTags → ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"]，用于筛选与中文展示
}, headers=h)  # 设定 请求头：请求头
check("画像确认", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
r = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},  # 设定 r：要素抽取、文档标识、版本标识
           headers={**h, "Idempotency-Key": f"m45-extract-{RK}"})  # 设定 请求头：请求头
check("创建抽取任务", r.status_code == 202, body(r)) # 传入或设定 对应字段：请求体
jid = body(r)["data"]["id"]  # 设定 jid：请求体
r = c.get(f"/extraction/jobs/{jid}/results?conforms=1", headers=h)  # 设定 r：要素抽取、七要素合规校验、请求头
res = body(r).get("data", {})  # 设定 res：请求体
conf_items = res.get("items", [])  # 设定 conf_items：数据条目
check("有闸门通过候选", len(conf_items) > 0, res) # 调用 len：获取集合长度
if not conf_items:  # 条件判定：not conf_items:，命中后进入对应处理分支
    print("!! 无 conforms 候选，后续提升测试跳过")  # 执行调用：七要素合规校验
    raise SystemExit(1)  # 抛出异常：SystemExit(1)，中止当前流程并向上层传播
result_id = conf_items[0]["id"] # 设定 result_id：保存当前步骤处理结果

# 3. 复核队列（自动入队：抽取时 conforms 候选进队列？需确认；否则手动验证决策端点）
r = c.get("/review/queue?status=pending&limit=100", headers=h)
q = body(r).get("data", {})  # 设定 q：请求体
print("  复核队列总数:", q.get("total"))  # 执行调用：总条数
check("复核队列可查", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
# 若队列为空，直接对 result 决策（decide 要求队列存在）——这里应已有自动入队
queue_items = q.get("items", [])
# 只认本次抽取产生的候选（按 result id 匹配），避免命中历史已处理项导致 409
own_result_ids = {it["id"] for it in conf_items}
extraction_q = [it for it in queue_items # 设定 extraction_q：保存当前步骤处理结果
                if it.get("targetType") == "extraction_result"  # 条件判定：抽取候选结果表，命中后进入对应处理分支
                and it.get("targetId") in own_result_ids # 调用 get：按键读取字段值
                and it.get("status") == "pending"]  # 设定 状态：状态
check("抽取候选已入复核队列", len(extraction_q) > 0, queue_items[:3]) # 调用 len：获取集合长度

# 4. 复核决策：approved 提升为正式实例
target = extraction_q[0]["targetId"] if extraction_q else conf_items[0]["id"]
r = c.post(f"/review/extraction_result/{target}/decision",  # 设定 r：抽取候选结果表、复核
           json={"decision": "approved", "note": "冒烟测试采纳"}, headers=h)  # 设定 json：请求头
check("复核决策approved", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
dec = body(r).get("data", {})  # 设定 dec：请求体
iid = dec.get("instance_id") # 调用 get：按键读取字段值
check("提升到正式实例", bool(iid), body(r))  # 执行调用：请求体
if iid:  # 条件判定：iid:，命中后进入对应处理分支
    check("决策返回instance_id", isinstance(iid, int), iid) # 调用 isinstance：校验对象类型

# 5. 实例详情（四维归属）
r = c.get(f"/instances/{iid}", headers=h) if iid else None
if r:  # 条件判定：r:，命中后进入对应处理分支
    inst = body(r).get("data", {})  # 设定 inst：请求体
    check("实例详情可查", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
    check("实例含本体维", bool(inst.get("ontologyNodeId")), inst) # 调用 get：按键读取字段值
    check("实例含证据维(nodeLinks)", "nodeLinks" in inst, inst.keys()) # 调用 keys：执行对应业务步骤
    check("四维字段齐全", all(k in inst for k in ("nodeLinks", "views", "domains", "tasks")), inst.keys())  # 执行调用：领域来源集合
    print("  实例态:", inst.get("lifecycleState"), "本体节点:", inst.get("ontologyNodeId")) # 调用 get：按键读取字段值

# 6. 证据链
r = c.get(f"/instances/{iid}/evidence", headers=h) if iid else None
if r:  # 条件判定：r:，命中后进入对应处理分支
    check("证据链可查", r.status_code == 200 and isinstance(body(r).get("data"), list), body(r)) # 传入或设定 对应字段：请求体

# 7. 实例组合检索（四维交叉 + 密级）
r = c.get("/instances", params={"q": "联合", "page": 1, "limit": 10}, headers=h)
check("实例组合检索", r.status_code == 200 and body(r)["data"]["total"] >= 0, body(r)) # 传入或设定 对应字段：总条数、请求体
r = c.get("/instances", params={"viewCode": "AV-1"}, headers=h)  # 设定 r：请求头、请求参数
check("视图维交叉筛选", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体

# 8. PATCH 归属（人工覆盖写审计）
if iid:
    r = c.patch(f"/instances/{iid}", json={ # 调用 patch：执行对应业务步骤
        "views": ["AV-1"], "domains": ["陆域"], "tasks": ["T-01"]  # 处理领域来源集合
    }, headers=h)  # 设定 请求头：请求头
    check("PATCH四维归属", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
    r = c.get(f"/instances/{iid}", headers=h)  # 设定 r：请求头
    inst2 = body(r).get("data", {})  # 设定 inst2：请求体
    check("视图归属已写入", "AV-1" in inst2.get("views", []), inst2.get("views")) # 调用 get：按键读取字段值
    check("领域归属已写入", "陆域" in inst2.get("domains", []), inst2.get("domains"))  # 执行调用：领域来源集合

# 9. 生命周期 upsert（7态）
r = c.put("/lifecycle", json={
    "targetType": "instance", "targetId": iid, "knowledgeStatus": "approved"  # 处理知识实例
} if iid else {"targetType": "instance", "targetId": 99999, "knowledgeStatus": "approved"}, headers=h)  # 设定 知识实例、请求头：知识实例、请求头
check("生命周期upsert(approved)", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
if iid:  # 条件判定：iid:，命中后进入对应处理分支
    r = c.get("/lifecycle", params={"targetType": "instance", "targetId": iid}, headers=h)  # 设定 r：知识实例、请求头、请求参数
    check("生命周期查询", r.status_code == 200 and body(r)["data"]["knowledgeStatus"] == "approved", body(r)) # 传入或设定 对应字段：请求体
    check("发布态写publishedAt", bool(body(r)["data"].get("publishedAt")), body(r)["data"])  # 执行调用：请求体

# 10. 非法迁移 422（retracted -> approved 直接跳）
r = c.put("/lifecycle", json={
    "targetType": "test_target", "targetId": 1, "knowledgeStatus": "retracted" # 映射 targetType → test_target", "targetId": 1, "knowledgeStatus": "retracted，用于筛选与中文展示
}, headers=h)  # 设定 请求头：请求头
check("写入retracted态", r.status_code in (200, 400, 422), body(r))  # 执行调用：请求体
r = c.put("/lifecycle", json={ # 调用 put：执行对应业务步骤
    "targetType": "test_target", "targetId": 1, "knowledgeStatus": "approved" # 映射 targetType → test_target", "targetId": 1, "knowledgeStatus": "approved，用于筛选与中文展示
}, headers=h)  # 设定 请求头：请求头
check("终态跳approved被拒(422)", r.status_code == 422, body(r)) # 传入或设定 对应字段：请求体

# 11. 发布门禁：一致性检查（approved 实例应通过；无证据实例应被拒）
if iid:
    r = c.post("/lifecycle/publish", json={"targetType": "instance", "targetId": iid, "note": "冒烟发布"}, headers=h)  # 设定 r：知识实例、请求头
    check("实例发布通过一致性检查", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
# 造一个无证据实例：直接插库模拟，再发布应被拒
import sqlite3
conn = sqlite3.connect("data/kg.db") # 调用 connect：执行对应业务步骤
fake = conn.execute( # 调用 execute：执行数据库语句
    "INSERT INTO instance(ontology_node_id,label,source_channel,review_status,classification,"  # 处理本体节点锚点、密级、抽取通道、复核状态、知识实例
    "lifecycle_state,created_at,updated_at) VALUES(1,'无证据测试','manual','approved',0,'candidate',datetime('now'),datetime('now'))"  # 处理创建时间、更新时间
).lastrowid # 按业务契约完成当前步骤处理
conn.commit(); conn.close() # 调用 close：执行对应业务步骤
r = c.put("/lifecycle", json={"targetType": "instance", "targetId": fake, "knowledgeStatus": "candidate"}, headers=h)  # 设定 r：知识实例、请求头
r = c.post("/lifecycle/publish", json={"targetType": "instance", "targetId": fake}, headers=h)  # 设定 r：知识实例、请求头
check("无证据实例发布被拒(422)", r.status_code == 422, body(r)) # 传入或设定 对应字段：请求体
viol = body(r).get("data", {}).get("violations", [])  # 设定 viol：校核违规项、请求体
check("违规含C10一致性编号", any(v.get("rule") == "C10" for v in viol), viol)  # 设定 规则通道：规则通道

# 12. 视角/视图
r = c.get("/viewpoints", headers=h)
vps = body(r).get("data", [])  # 设定 vps：请求体
check("8视角列表", r.status_code == 200 and len(vps) == 8, f"count={len(vps) if isinstance(vps,list) else vps}") # 调用 isinstance：校验对象类型
r = c.get("/views", headers=h)  # 设定 r：请求头
views = body(r).get("data", [])  # 设定 views：请求体
check("52视图列表", r.status_code == 200 and len(views) == 52, f"count={len(views) if isinstance(views,list) else views}") # 调用 isinstance：校验对象类型
r = c.get("/views", params={"coverage": "gap"}, headers=h)  # 设定 r：请求头、请求参数
gaps = body(r).get("data", [])  # 设定 gaps：请求体
check("21个gap视图", len(gaps) == 21, f"count={len(gaps)}") # 调用 len：获取集合长度
# gap 视图 rows 返回三件套
gap_code = gaps[0]["code"] if gaps else "AV-1"
r = c.get(f"/views/{gap_code}/rows", headers=h)  # 设定 r：请求头
rows_data = body(r).get("data", {})  # 设定 rows_data：请求体
check("gap视图rows为空", r.status_code == 200 and rows_data.get("rows") == [], body(r)) # 传入或设定 对应字段：请求体
gn = rows_data.get("gapNotice") or {} # 调用 get：按键读取字段值
check("gap三件套齐全", all(k in gn for k in ("whyGap", "needSource", "related")), gn) # 调用 in：执行对应业务步骤
# data 视图 rows（可能有投影实例）
r = c.get("/views/AV-1/rows", headers=h)
check("视图投影rows可查", r.status_code == 200 and "rows" in body(r).get("data", {}), body(r)) # 传入或设定 对应字段：请求体

# 13. 密级过滤：低密级用户看不到高密级实例
low_user = f"low_clear_{RK}"
r = c.post("/auth/users", json={ # 调用 post：执行对应业务步骤
    "username": low_user, "displayName": "低密级用户", "password": "Low@12345", # 映射 username → low_user, "displayName": "低密级用户", "password": "Low@12345，用于筛选与中文展示
    "role": "analyst", "maxClearance": 0  # 处理角色
}, headers=h)  # 设定 请求头：请求头
check("创建低密级用户", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
r = c.post("/auth/login", json={"username": low_user, "password": "Low@12345"}) # 调用 post：执行对应业务步骤
low_h = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}  # 设定 low_h：请求体
# 实例密级1，低密级(max=0)详情应被拒403
r = c.get(f"/instances/{conf_items[0].get('id', 1)}", headers=low_h)
# 用真实提升的实例 id
r = c.get("/instances", headers=h)
all_inst = body(r).get("data", {}).get("items", [])  # 设定 all_inst：数据条目、请求体
if all_inst:  # 条件判定：all_inst:，命中后进入对应处理分支
    iid = all_inst[0]["id"] # 设定 iid：保存当前步骤处理结果
    r_high = c.get(f"/instances/{iid}", headers=h)  # 设定 r_high：请求头
    r_low = c.get(f"/instances/{iid}", headers=low_h)  # 设定 r_low：请求头
    check("高密级用户可见实例", r_high.status_code == 200, body(r_high)) # 传入或设定 对应字段：请求体
    check("低密级用户越权被拒(403)", r_low.status_code == 403, body(r_low)) # 传入或设定 对应字段：请求体
else:  # 兜底分支：上述条件均未命中时执行
    check("存在可查实例", False, "无实例") # 调用 check：执行对应业务步骤

print(f"\n=== 结果: {passed} PASS / {failed} FAIL ===") # 传入 print(f"\n 参数
raise SystemExit(0 if failed == 0 else 1)  # 抛出异常：SystemExit(0 if failed == 0 else 1)，中止当前流程并向上层传播

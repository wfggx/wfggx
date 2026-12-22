"""M2/M3 端到端冒烟：术语对齐 + 要素抽取 + 闸门 + 密级。"""
import json  # 引入 json：提供本模块所需的基础能力
import httpx  # 引入 httpx：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
c = httpx.Client(base_url=BASE, timeout=60) # 调用 Client：执行对应业务步骤
passed = failed = 0 # 设定 passed：保存当前步骤处理结果


def check(name, cond, detail=""):  # 定义 check：名称
    global passed, failed # 按业务契约完成当前步骤处理
    if cond:  # 条件判定：cond:，命中后进入对应处理分支
        passed += 1 # 传入 passed + 参数
        print(f"  [PASS] {name}")  # 执行调用：名称
    else:  # 兜底分支：上述条件均未命中时执行
        failed += 1 # 传入 failed + 参数
        print(f"  [FAIL] {name} {detail}")  # 执行调用：名称


def body(r):  # 定义 body：请求体
    return r.json() # 调用 json：执行对应业务步骤


# 1. 登录
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
check("登录", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
tok = body(r)["data"]["access_token"]  # 设定 tok：请求体
h = {"Authorization": f"Bearer {tok}"} # 设定 h：保存当前步骤处理结果

# 2. 导入含术语的条令样本（中文，含别名/缩写 JFC、ROE）
sample = """===== PAGE 1 =====

联合部队指挥官应当统一指挥所属部队，并与火力支援中心协调行动。

交战规则（ROE）由 competent authority 制定，禁止擅自交战。

===== PAGE 2 =====

联合部队指挥官（JFC）负责联合作战区域的战斗力建设，目标是达成作战效果。
"""
r = c.post("/documents", data={"classification": "1", "title": "M2M3测试条令"},  # 设定 r：密级、标题
           files={"file": ("doctrine.txt", sample.encode(), "text/plain")}, # 调用 encode：执行对应业务步骤
           headers={**h, "Idempotency-Key": "m2m3-import"})  # 设定 请求头：请求头
check("导入文档", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
did = body(r)["data"]["documentId"]  # 设定 did：文档标识、请求体
vid = body(r)["data"]["versionId"]  # 设定 vid：版本标识、请求体

# 3. 解析分段
r = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},
           headers={**h, "Idempotency-Key": "m2m3-parse"})  # 设定 请求头：请求头
check("解析分段", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体

# 4. 画像确认（前置门禁）
r = c.get(f"/documents/{did}/profile", headers=h)
prof = body(r).get("data") or {}  # 设定 prof：请求体
print("  画像当前状态:", prof.get("profileStatus")) # 调用 get：按键读取字段值
r = c.put(f"/documents/{did}/profile", json={ # 调用 put：执行对应业务步骤
    "classification": 1, "confirm": True,  # 处理密级
    "domainTags": ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"] # 映射 domainTags → ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"]，用于筛选与中文展示
}, headers=h)  # 设定 请求头：请求头
check("画像确认", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体

# 4b. 未确认前抽取应被拒（用另一文档验证门禁）——此处已确认，直接验证确认后可抽

# 5. M2 术语对齐 analyze（幂等）
r = c.post(f"/documents/{did}/term-alignment/analyze", headers={**h, "Idempotency-Key": "m2m3-align"})
check("术语对齐analyze", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
a1 = body(r).get("data", {})  # 设定 a1：请求体
print("  对齐统计:", a1.get("distribution"), "total:", a1.get("total"))  # 执行调用：总条数
check("对齐候选>0", a1.get("total", 0) > 0, a1)  # 执行调用：总条数
check("五分类齐全(distro是dict)", isinstance(a1.get("distribution"), dict)) # 调用 get：按键读取字段值
r2 = c.post(f"/documents/{did}/term-alignment/analyze", headers={**h, "Idempotency-Key": "m2m3-align"})  # 设定 r2：术语对齐、请求头、运行术语库
check("对齐幂等命中", body(r2).get("data", {}).get("idempotent") is True)  # 执行调用：请求体

# 6. M2 对齐候选列表 + 裁决
r = c.get(f"/documents/{did}/term-alignment", headers=h)
lst = body(r).get("data", {})  # 设定 lst：请求体
check("对齐列表", r.status_code == 200 and lst.get("total", 0) > 0, body(r)) # 传入或设定 对应字段：总条数、请求体
items = lst.get("items", [])  # 接收数据条目入参，供本步骤按该维度处理
match_types = {it.get("matchType") for it in items}  # 设定 match_types：数据条目
print("  候选matchType:", match_types) # 按业务契约完成当前步骤处理
# 找 synonym_acronym（JFC/ROE）验证别名命中
has_acronym = "synonym_acronym" in match_types
check("别名/缩写命中(synonym_acronym)", has_acronym, f"types={match_types}") # 调用 check：执行对应业务步骤
if items:  # 条件判定：数据条目，命中后进入对应处理分支
    cid = items[0]["id"]  # 设定 cid：数据条目
    r = c.post(f"/term-alignment/{cid}/decision", json={"decision": "approved", "note": "冒烟测试"},  # 设定 r：术语对齐、运行术语库
               headers=h)  # 设定 请求头：请求头
    check("对齐裁决", r.status_code == 200 and body(r)["data"]["decision"] == "approved", body(r)) # 传入或设定 对应字段：请求体

# 7. M3 抽取任务（走 rule 通道 + 闸门）
r = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},
           headers={**h, "Idempotency-Key": "m2m3-extract"})  # 设定 请求头：请求头
check("创建抽取任务(202)", r.status_code == 202, body(r)) # 传入或设定 对应字段：请求体
job = body(r).get("data", {})  # 设定 job：请求体
jid = job.get("id") # 调用 get：按键读取字段值
check("任务完成状态", job.get("status") == "done", job)  # 设定 状态：状态
check("通道记录为rule", job.get("channelUsed") == "rule", job)  # 接收规则通道入参，供本步骤按该维度处理
print("  进度:", job.get("progress"), "降级轨迹:", job.get("degradedFrom")) # 调用 get：按键读取字段值

# 8. 抽取结果 + 闸门统计
r = c.get(f"/extraction/jobs/{jid}/results", headers=h)
res = body(r).get("data", {})  # 设定 res：请求体
check("候选结果列表", r.status_code == 200 and res.get("total", 0) > 0, body(r)) # 传入或设定 对应字段：总条数、请求体
print("  候选:", res.get("total"), "闸门通过:", res.get("conformsCount"))  # 执行调用：合规候选数、总条数
r_items = res.get("items", [])  # 设定 r_items：数据条目
# 每条 conforming 必须有 evidence；违规必须带 C 编号
all_codes = {v.get("rule") for it in r_items for v in it.get("violations", [])}
print("  闸门违规编号:", all_codes) # 按业务契约完成当前步骤处理
check("违规带C编号", all(c and c.startswith("C") for c in all_codes if c), all_codes) # 调用 startswith：执行对应业务步骤
conf_items = [it for it in r_items if it.get("conforms")]  # 设定 conf_items：七要素合规校验
check("闸门通过候选均有证据", all(it.get("evidence") for it in conf_items), "有conform候选缺evidence")  # 执行调用：证据锚点

# 9. 幂等：重复创建 job 返回同一 job
r2 = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},
            headers={**h, "Idempotency-Key": "m2m3-extract"})  # 设定 请求头：请求头
check("抽取任务幂等", body(r2).get("data", {}).get("id") == jid)  # 设定 请求体：请求体

print(f"\n=== 结果: {passed} PASS / {failed} FAIL ===") # 传入 print(f"\n 参数
raise SystemExit(0 if failed == 0 else 1)  # 抛出异常：SystemExit(0 if failed == 0 else 1)，中止当前流程并向上层传播

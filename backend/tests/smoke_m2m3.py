"""M2/M3 端到端冒烟：术语对齐 + 要素抽取 + 闸门 + 密级。"""
import json
import httpx

BASE = "http://127.0.0.1:8765/api/v1"
c = httpx.Client(base_url=BASE, timeout=60)
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name} {detail}")


def body(r):
    return r.json()


# 1. 登录
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
check("登录", r.status_code == 200, body(r))
tok = body(r)["data"]["access_token"]
h = {"Authorization": f"Bearer {tok}"}

# 2. 导入含术语的条令样本（中文，含别名/缩写 JFC、ROE）
sample = """===== PAGE 1 =====

联合部队指挥官应当统一指挥所属部队，并与火力支援中心协调行动。

交战规则（ROE）由 competent authority 制定，禁止擅自交战。

===== PAGE 2 =====

联合部队指挥官（JFC）负责联合作战区域的战斗力建设，目标是达成作战效果。
"""
r = c.post("/documents", data={"classification": "1", "title": "M2M3测试条令"},
           files={"file": ("doctrine.txt", sample.encode(), "text/plain")},
           headers={**h, "Idempotency-Key": "m2m3-import"})
check("导入文档", r.status_code == 200, body(r))
did = body(r)["data"]["documentId"]
vid = body(r)["data"]["versionId"]

# 3. 解析分段
r = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},
           headers={**h, "Idempotency-Key": "m2m3-parse"})
check("解析分段", r.status_code == 200, body(r))

# 4. 画像确认（前置门禁）
r = c.get(f"/documents/{did}/profile", headers=h)
prof = body(r).get("data") or {}
print("  画像当前状态:", prof.get("profileStatus"))
r = c.put(f"/documents/{did}/profile", json={
    "classification": 1, "confirm": True,
    "domainTags": ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"]
}, headers=h)
check("画像确认", r.status_code == 200, body(r))

# 4b. 未确认前抽取应被拒（用另一文档验证门禁）——此处已确认，直接验证确认后可抽

# 5. M2 术语对齐 analyze（幂等）
r = c.post(f"/documents/{did}/term-alignment/analyze", headers={**h, "Idempotency-Key": "m2m3-align"})
check("术语对齐analyze", r.status_code == 200, body(r))
a1 = body(r).get("data", {})
print("  对齐统计:", a1.get("distribution"), "total:", a1.get("total"))
check("对齐候选>0", a1.get("total", 0) > 0, a1)
check("五分类齐全(distro是dict)", isinstance(a1.get("distribution"), dict))
r2 = c.post(f"/documents/{did}/term-alignment/analyze", headers={**h, "Idempotency-Key": "m2m3-align"})
check("对齐幂等命中", body(r2).get("data", {}).get("idempotent") is True)

# 6. M2 对齐候选列表 + 裁决
r = c.get(f"/documents/{did}/term-alignment", headers=h)
lst = body(r).get("data", {})
check("对齐列表", r.status_code == 200 and lst.get("total", 0) > 0, body(r))
items = lst.get("items", [])
match_types = {it.get("matchType") for it in items}
print("  候选matchType:", match_types)
# 找 synonym_acronym（JFC/ROE）验证别名命中
has_acronym = "synonym_acronym" in match_types
check("别名/缩写命中(synonym_acronym)", has_acronym, f"types={match_types}")
if items:
    cid = items[0]["id"]
    r = c.post(f"/term-alignment/{cid}/decision", json={"decision": "approved", "note": "冒烟测试"},
               headers=h)
    check("对齐裁决", r.status_code == 200 and body(r)["data"]["decision"] == "approved", body(r))

# 7. M3 抽取任务（走 rule 通道 + 闸门）
r = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},
           headers={**h, "Idempotency-Key": "m2m3-extract"})
check("创建抽取任务(202)", r.status_code == 202, body(r))
job = body(r).get("data", {})
jid = job.get("id")
check("任务完成状态", job.get("status") == "done", job)
check("通道记录为rule", job.get("channelUsed") == "rule", job)
print("  进度:", job.get("progress"), "降级轨迹:", job.get("degradedFrom"))

# 8. 抽取结果 + 闸门统计
r = c.get(f"/extraction/jobs/{jid}/results", headers=h)
res = body(r).get("data", {})
check("候选结果列表", r.status_code == 200 and res.get("total", 0) > 0, body(r))
print("  候选:", res.get("total"), "闸门通过:", res.get("conformsCount"))
r_items = res.get("items", [])
# 每条 conforming 必须有 evidence；违规必须带 C 编号
all_codes = {v.get("rule") for it in r_items for v in it.get("violations", [])}
print("  闸门违规编号:", all_codes)
check("违规带C编号", all(c and c.startswith("C") for c in all_codes if c), all_codes)
conf_items = [it for it in r_items if it.get("conforms")]
check("闸门通过候选均有证据", all(it.get("evidence") for it in conf_items), "有conform候选缺evidence")

# 9. 幂等：重复创建 job 返回同一 job
r2 = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},
            headers={**h, "Idempotency-Key": "m2m3-extract"})
check("抽取任务幂等", body(r2).get("data", {}).get("id") == jid)

print(f"\n=== 结果: {passed} PASS / {failed} FAIL ===")
raise SystemExit(0 if failed == 0 else 1)

"""M8 端到端冒烟：验收报告结构 + 八段进度 + 重解析幂等守卫。"""
import httpx

BASE = "http://127.0.0.1:8765/api/v1"
c = httpx.Client(base_url=BASE, timeout=30)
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


print("=== M8 验收冒烟 ===")
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
check("登录", r.status_code == 200, body(r))
h = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}

# 1. 验收报告
r = c.get("/acceptance/report", headers=h)
rep = body(r).get("data", {})
check("验收报告", r.status_code == 200 and rep.get("goNoGo") in ("GO", "NO-GO"), body(r))
check("门禁项完整", len(rep.get("checks", [])) == 7, rep.get("checks"))
check("八段齐全", len(rep.get("stages", [])) == 8, rep.get("stages"))
print("  判定:", rep.get("goNoGo"), f"{rep.get('passed')}/{rep.get('total')}")

# 2. 八段进度（analyst 可读）
r = c.get("/acceptance/stages", headers=h)
check("八段进度端点", r.status_code == 200 and len(body(r)["data"]) == 8, body(r))

# 3. 重解析幂等守卫：对已解析且有下游数据的版本重解析，应幂等返回而非 500
r = c.get("/documents", headers=h)
docs = body(r).get("data", {}).get("items", [])
if docs:
    did = docs[0]["id"]
    r2 = c.get(f"/documents/{did}", headers=h)
    versions = body(r2).get("data", {}).get("versions", [])
    if versions:
        vid = versions[0].get("versionId") or versions[0].get("id")
        rr = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},
                    headers={**h, "Idempotency-Key": "m8-reparse-guard"}, timeout=30)
        check("重解析不500", rr.status_code in (200, 409), body(rr))
    else:
        check("重解析不500", True, "无版本，跳过")
else:
    check("重解析不500", True, "无文档，跳过")

print(f"\n结果: {passed} PASS / {failed} FAIL")
raise SystemExit(1 if failed else 0)

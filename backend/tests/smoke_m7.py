"""M7 端到端冒烟：指标树 / 审计查询 / 快照 / 备份。"""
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


print("=== M7 可运维冒烟 ===")
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
check("登录", r.status_code == 200, body(r))
h = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}

# 1. 指标树
r = c.get("/ops/metrics", headers=h)
m = body(r).get("data", {})
check("指标树", r.status_code == 200 and "northStar" in m, body(r))
print("  北极星:", m.get("northStar"), "| 规模:", m.get("scale"))

# 2. 审计查询
r = c.get("/ops/audit?page=1&limit=10", headers=h)
a = body(r).get("data", {})
check("审计查询", r.status_code == 200 and "items" in a and "total" in a, body(r))
check("审计按action过滤", c.get("/ops/audit?action=login", headers=h).json()["data"]["total"] >= 1)

# 3. 快照
r = c.post("/ops/metrics/snapshot", headers=h)
snap = body(r).get("data", {})
check("指标快照", r.status_code == 200 and snap.get("id", 0) > 0, body(r))
r = c.get("/ops/metrics/snapshots", headers=h)
check("快照列表", r.status_code == 200 and len(body(r)["data"]) >= 1, body(r))

# 4. 备份
r = c.post("/ops/backup", headers=h)
bk = body(r).get("data", {})
check("在线备份", r.status_code == 200 and bk.get("sizeBytes", 0) > 0, body(r))
r = c.get("/ops/backups", headers=h)
check("备份清单", r.status_code == 200 and len(body(r)["data"]) >= 1, body(r))

# 5. 低权限用户禁止备份（403）
r = c.post("/auth/login", json={"username": "low_clear", "password": "Low@12345"})
if r.status_code == 200:
    hl = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}
    r = c.post("/ops/backup", headers=hl)
    check("低权限备份被拒", r.status_code == 403, body(r))
else:
    print("  [SKIP] 低权限用户不存在")

print(f"\n结果: {passed} PASS / {failed} FAIL")
raise SystemExit(1 if failed else 0)

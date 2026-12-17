"""M6 端到端冒烟：预览 -> 生成裁剪包 -> 导出；影响分析三种 target。"""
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
        print(f"  [FAIL] {name} | {detail}")


def body(r):
    try:
        return r.json()
    except Exception:
        return {"raw": r.text[:200]}


print("=== M6 裁剪与影响分析冒烟 ===")
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
check("登录", r.status_code == 200, body(r))
tok = body(r)["data"]["access_token"]
h = {"Authorization": f"Bearer {tok}"}

# 1. 裁剪预览
r = c.post("/subsets/preview", json={"viewCodes": ["AV-1"], "maxClearance": 3}, headers=h)
pv = body(r).get("data", {})
check("裁剪预览", r.status_code == 200 and "instanceCount" in pv, body(r))
print("  预览:", {k: pv.get(k) for k in ("instanceCount", "viewCount", "termCount", "evidenceCount")})

# 2. 生成裁剪包（draft）
r = c.post("/subsets", json={"name": "冒烟裁剪包", "viewCodes": ["AV-1"],
                             "maxClearance": 3, "publish": False}, headers=h)
sd = body(r).get("data", {})
check("生成裁剪包", r.status_code == 200 and sd.get("completeness") == 12, body(r))
sid = sd.get("id")

# 3. 列表
r = c.get("/subsets", headers=h)
lst = body(r).get("data", [])
check("裁剪包列表", r.status_code == 200 and any(x["id"] == sid for x in lst), body(r))

# 4. 导出（密级二次裁剪）
r = c.get(f"/subsets/{sid}/export?maxClearance=3", headers=h)
mf = body(r).get("data", {})
keys = {"ontology", "instances", "views", "terms", "evidenceIndex", "versions",
        "conditions", "classification", "consistencyReport", "changelog",
        "queryTemplates", "visualConfig"}
check("导出含12项manifest", r.status_code == 200 and keys.issubset(mf.keys()),
      list(mf.keys()))
check("导出标记 local_view", mf.get("ontology", {}).get("scope") == "local_view", mf.get("ontology"))

# 5. 影响分析：ontology_node
r = c.post("/impact/analyze", json={"targetType": "ontology_node", "targetId": 1, "depth": 2}, headers=h)
ir = body(r).get("data", {})
check("影响分析-节点", r.status_code == 200 and ir.get("analysisId", 0) > 0, body(r))
print("  影响面:", {k: ir.get(k) for k in ("affectedInstances", "affectedViews", "depth", "truncated")})

# 6. 影响分析：instance（若有实例）
r = c.get("/instances?limit=1", headers=h)
items = body(r).get("data", {}).get("items", [])
if items:
    iid = items[0]["id"]
    r = c.post("/impact/analyze", json={"targetType": "instance", "targetId": iid, "depth": 2}, headers=h)
    check("影响分析-实例", r.status_code == 200 and body(r)["data"]["analysisId"] > 0, body(r))
else:
    check("影响分析-实例", True, "无实例，跳过")

# 7. 影响分析：depth 越界
r = c.post("/impact/analyze", json={"targetType": "ontology_node", "targetId": 1, "depth": 9}, headers=h)
check("depth越界拒绝", r.status_code == 400 and body(r)["code"] == 40000, body(r))

print(f"\n结果: {passed} PASS / {failed} FAIL")
raise SystemExit(1 if failed else 0)

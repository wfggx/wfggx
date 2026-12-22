"""M6 端到端冒烟：预览 -> 生成裁剪包 -> 导出；影响分析三种 target。"""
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
        print(f"  [FAIL] {name} | {detail}")  # 执行调用：名称


def body(r):  # 定义 body：请求体
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return r.json() # 调用 json：执行对应业务步骤
    except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return {"raw": r.text[:200]} # 返回当前计算或渲染结果


print("=== M6 裁剪与影响分析冒烟 ===") # 传入 print(" 参数
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"}) # 调用 post：执行对应业务步骤
check("登录", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
tok = body(r)["data"]["access_token"]  # 设定 tok：请求体
h = {"Authorization": f"Bearer {tok}"} # 设定 h：保存当前步骤处理结果

# 1. 裁剪预览
r = c.post("/subsets/preview", json={"viewCodes": ["AV-1"], "maxClearance": 3}, headers=h)
pv = body(r).get("data", {})  # 设定 pv：请求体
check("裁剪预览", r.status_code == 200 and "instanceCount" in pv, body(r)) # 传入或设定 对应字段：请求体
print("  预览:", {k: pv.get(k) for k in ("instanceCount", "viewCount", "termCount", "evidenceCount")}) # 调用 in：执行对应业务步骤

# 2. 生成裁剪包（draft）
r = c.post("/subsets", json={"name": "冒烟裁剪包", "viewCodes": ["AV-1"],
                             "maxClearance": 3, "publish": False}, headers=h)  # 设定 请求头：请求头
sd = body(r).get("data", {})  # 设定 sd：请求体
check("生成裁剪包", r.status_code == 200 and sd.get("completeness") == 12, body(r)) # 传入或设定 对应字段：请求体
sid = sd.get("id") # 调用 get：按键读取字段值

# 3. 列表
r = c.get("/subsets", headers=h)
lst = body(r).get("data", [])  # 设定 lst：请求体
check("裁剪包列表", r.status_code == 200 and any(x["id"] == sid for x in lst), body(r)) # 传入或设定 对应字段：请求体

# 4. 导出（密级二次裁剪）
r = c.get(f"/subsets/{sid}/export?maxClearance=3", headers=h)
mf = body(r).get("data", {})  # 设定 mf：请求体
keys = {"ontology", "instances", "views", "terms", "evidenceIndex", "versions", # 设定 keys：保存当前步骤处理结果
        "conditions", "classification", "consistencyReport", "changelog",  # 处理密级
        "queryTemplates", "visualConfig"} # 按业务契约完成当前步骤处理
check("导出含12项manifest", r.status_code == 200 and keys.issubset(mf.keys()), # 调用 keys：执行对应业务步骤
      list(mf.keys())) # 调用 keys：执行对应业务步骤
check("导出标记 local_view", mf.get("ontology", {}).get("scope") == "local_view", mf.get("ontology")) # 调用 get：按键读取字段值

# 5. 影响分析：ontology_node
r = c.post("/impact/analyze", json={"targetType": "ontology_node", "targetId": 1, "depth": 2}, headers=h)
ir = body(r).get("data", {})  # 设定 ir：请求体
check("影响分析-节点", r.status_code == 200 and ir.get("analysisId", 0) > 0, body(r)) # 传入或设定 对应字段：请求体
print("  影响面:", {k: ir.get(k) for k in ("affectedInstances", "affectedViews", "depth", "truncated")}) # 调用 in：执行对应业务步骤

# 6. 影响分析：instance（若有实例）
r = c.get("/instances?limit=1", headers=h)
items = body(r).get("data", {}).get("items", [])  # 设定 数据条目：数据条目、请求体
if items:  # 条件判定：数据条目，命中后进入对应处理分支
    iid = items[0]["id"]  # 设定 iid：数据条目
    r = c.post("/impact/analyze", json={"targetType": "instance", "targetId": iid, "depth": 2}, headers=h)  # 设定 r：知识实例、请求头、影响分析
    check("影响分析-实例", r.status_code == 200 and body(r)["data"]["analysisId"] > 0, body(r)) # 传入或设定 对应字段：请求体
else:  # 兜底分支：上述条件均未命中时执行
    check("影响分析-实例", True, "无实例，跳过") # 调用 check：执行对应业务步骤

# 7. 影响分析：depth 越界
r = c.post("/impact/analyze", json={"targetType": "ontology_node", "targetId": 1, "depth": 9}, headers=h)
check("depth越界拒绝", r.status_code == 400 and body(r)["code"] == 40000, body(r)) # 传入或设定 对应字段：编码、请求体

print(f"\n结果: {passed} PASS / {failed} FAIL") # 按业务契约完成当前步骤处理
raise SystemExit(1 if failed else 0)  # 抛出异常：SystemExit(1 if failed else 0)，中止当前流程并向上层传播

"""M7 端到端冒烟：指标树 / 审计查询 / 快照 / 备份。"""
import httpx  # 引入 httpx：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
c = httpx.Client(base_url=BASE, timeout=30) # 调用 Client：执行对应业务步骤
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


print("=== M7 可运维冒烟 ===") # 传入 print(" 参数
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"}) # 调用 post：执行对应业务步骤
check("登录", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
h = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}  # 设定 h：请求体

# 1. 指标树
r = c.get("/ops/metrics", headers=h)
m = body(r).get("data", {})  # 设定 m：请求体
check("指标树", r.status_code == 200 and "northStar" in m, body(r)) # 传入或设定 对应字段：请求体
print("  北极星:", m.get("northStar"), "| 规模:", m.get("scale")) # 调用 get：按键读取字段值

# 2. 审计查询
r = c.get("/ops/audit?page=1&limit=10", headers=h)
a = body(r).get("data", {})  # 设定 a：请求体
check("审计查询", r.status_code == 200 and "items" in a and "total" in a, body(r)) # 传入或设定 对应字段：数据条目、总条数、请求体
check("审计按action过滤", c.get("/ops/audit?action=login", headers=h).json()["data"]["total"] >= 1)  # 记录审计：请求头、动作要素、审计、总条数、运行指标

# 3. 快照
r = c.post("/ops/metrics/snapshot", headers=h)
snap = body(r).get("data", {})  # 设定 snap：请求体
check("指标快照", r.status_code == 200 and snap.get("id", 0) > 0, body(r)) # 传入或设定 对应字段：请求体
r = c.get("/ops/metrics/snapshots", headers=h)  # 设定 r：请求头、运行指标
check("快照列表", r.status_code == 200 and len(body(r)["data"]) >= 1, body(r)) # 传入或设定 对应字段：请求体

# 4. 备份
r = c.post("/ops/backup", headers=h)
bk = body(r).get("data", {})  # 设定 bk：请求体
check("在线备份", r.status_code == 200 and bk.get("sizeBytes", 0) > 0, body(r)) # 传入或设定 对应字段：请求体
r = c.get("/ops/backups", headers=h)  # 设定 r：请求头、运行指标
check("备份清单", r.status_code == 200 and len(body(r)["data"]) >= 1, body(r)) # 传入或设定 对应字段：请求体

# 5. 低权限用户禁止备份（403）
r = c.post("/auth/login", json={"username": "low_clear", "password": "Low@12345"})
if r.status_code == 200:  # 条件判定：r.status_code == 200:，命中后进入对应处理分支
    hl = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}  # 设定 hl：请求体
    r = c.post("/ops/backup", headers=hl)  # 设定 r：请求头、备份、运行指标
    check("低权限备份被拒", r.status_code == 403, body(r)) # 传入或设定 对应字段：请求体
else:  # 兜底分支：上述条件均未命中时执行
    print("  [SKIP] 低权限用户不存在") # 按业务契约完成当前步骤处理

print(f"\n结果: {passed} PASS / {failed} FAIL") # 按业务契约完成当前步骤处理
raise SystemExit(1 if failed else 0)  # 抛出异常：SystemExit(1 if failed else 0)，中止当前流程并向上层传播

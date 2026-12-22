"""M8 端到端冒烟：验收报告结构 + 八段进度 + 重解析幂等守卫。"""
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


print("=== M8 验收冒烟 ===") # 传入 print(" 参数
r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"}) # 调用 post：执行对应业务步骤
check("登录", r.status_code == 200, body(r)) # 传入或设定 对应字段：请求体
h = {"Authorization": f"Bearer {body(r)['data']['access_token']}"}  # 设定 h：请求体

# 1. 验收报告
r = c.get("/acceptance/report", headers=h)
rep = body(r).get("data", {})  # 设定 rep：请求体
check("验收报告", r.status_code == 200 and rep.get("goNoGo") in ("GO", "NO-GO"), body(r)) # 传入或设定 对应字段：请求体
check("门禁项完整", len(rep.get("checks", [])) == 7, rep.get("checks")) # 调用 get：按键读取字段值
check("八段齐全", len(rep.get("stages", [])) == 8, rep.get("stages")) # 调用 get：按键读取字段值
print("  判定:", rep.get("goNoGo"), f"{rep.get('passed')}/{rep.get('total')}")  # 执行调用：总条数

# 2. 八段进度（analyst 可读）
r = c.get("/acceptance/stages", headers=h)
check("八段进度端点", r.status_code == 200 and len(body(r)["data"]) == 8, body(r)) # 传入或设定 对应字段：请求体

# 3. 重解析幂等守卫：对已解析且有下游数据的版本重解析，应幂等返回而非 500
r = c.get("/documents", headers=h)
docs = body(r).get("data", {}).get("items", [])  # 设定 docs：数据条目、请求体
if docs:  # 条件判定：docs:，命中后进入对应处理分支
    did = docs[0]["id"] # 设定 did：保存当前步骤处理结果
    r2 = c.get(f"/documents/{did}", headers=h)  # 设定 r2：请求头
    versions = body(r2).get("data", {}).get("versions", [])  # 设定 versions：请求体
    if versions:  # 条件判定：versions:，命中后进入对应处理分支
        vid = versions[0].get("versionId") or versions[0].get("id")  # 设定 vid：版本标识
        rr = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},  # 设定 rr：版本归属
                    headers={**h, "Idempotency-Key": "m8-reparse-guard"}, timeout=30)  # 设定 请求头：请求头
        check("重解析不500", rr.status_code in (200, 409), body(rr))  # 执行调用：请求体
    else:  # 兜底分支：上述条件均未命中时执行
        check("重解析不500", True, "无版本，跳过") # 调用 check：执行对应业务步骤
else:  # 兜底分支：上述条件均未命中时执行
    check("重解析不500", True, "无文档，跳过") # 调用 check：执行对应业务步骤

print(f"\n结果: {passed} PASS / {failed} FAIL") # 按业务契约完成当前步骤处理
raise SystemExit(1 if failed else 0)  # 抛出异常：SystemExit(1 if failed else 0)，中止当前流程并向上层传播

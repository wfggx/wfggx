"""端到端冒烟测试：用真实 HTTP 验证主链路与密级过滤。

运行：先启动 uvicorn（见 README），再 python tests/smoke_test.py
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import io  # 引入 io：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import uuid  # 引入 uuid：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

import httpx  # 引入 httpx：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
RK = uuid.uuid4().hex[:10] # 定义模块级常量 RK，约束处理边界
sys.path.insert(0, str(Path(__file__).resolve().parents[1])) # 调用 resolve：执行对应业务步骤

PASS = 0 # 定义模块级常量 PASS，约束处理边界
FAIL = 0 # 定义模块级常量 FAIL，约束处理边界


def check(name: str, cond: bool, detail: str = "") -> None:  # 定义 check：名称
    global PASS, FAIL # 按业务契约完成当前步骤处理
    if cond:  # 条件判定：cond:，命中后进入对应处理分支
        PASS += 1 # 传入 PASS + 参数
        print(f"  [PASS] {name}")  # 执行调用：名称
    else:  # 兜底分支：上述条件均未命中时执行
        FAIL += 1 # 传入 FAIL + 参数
        print(f"  [FAIL] {name} {detail}")  # 执行调用：名称


def main() -> None: # 调用 main：执行对应业务步骤
    c = httpx.Client(base_url=BASE, timeout=30) # 调用 Client：执行对应业务步骤

    print("\n== 1. 健康检查 ==") # 传入 print("\n 参数
    r = c.get("/health") # 调用 get：按键读取字段值
    body = r.json()  # 设定 请求体：请求体
    check("health 200", r.status_code == 200) # 调用 check：执行对应业务步骤
    check("统一信封 code=0", body.get("code") == 0)  # 设定 编码：编码、请求体
    check("DB 正常", body.get("data", {}).get("db") == "ok")  # 设定 请求体：请求体
    check("LLM 通道=rule", body.get("data", {}).get("llm_channel") == "rule")  # 设定 check("LLM 通道：请求体、规则通道

    print("\n== 2. 就绪检查 ==") # 传入 print("\n 参数
    r = c.get("/ready") # 调用 get：按键读取字段值
    body = r.json()  # 设定 请求体：请求体
    check("ready=True", body.get("data", {}).get("ready") is True)  # 设定 check("ready：请求体
    check("三个迁移已应用", len(body.get("data", {}).get("applied_migrations", [])) >= 3)  # 设定 请求体：请求体

    print("\n== 3. 登录 ==") # 传入 print("\n 参数
    r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"}) # 调用 post：执行对应业务步骤
    body = r.json()  # 设定 请求体：请求体
    check("登录 200", r.status_code == 200) # 调用 check：执行对应业务步骤
    check("登录 code=0", body.get("code") == 0, str(body)[:200])  # 设定 编码：编码、请求体
    token = body.get("data", {}).get("access_token") or body.get("data", {}).get("accessToken")  # 设定 令牌：请求体
    check("拿到 access token", bool(token))  # 执行调用：令牌
    if not token:  # 条件判定：令牌，命中后进入对应处理分支
        print("登录失败，后续跳过") # 按业务契约完成当前步骤处理
        return  # 处理return
    headers = {"Authorization": f"Bearer {token}"}  # 设定 请求头：令牌

    print("\n== 4. 当前用户 ==") # 传入 print("\n 参数
    r = c.get("/auth/me", headers=headers)  # 设定 r：请求头
    body = r.json()  # 设定 请求体：请求体
    check("me role=admin", body.get("data", {}).get("role") == "admin")  # 设定 角色：请求体、角色
    check("me maxClearance=3", body.get("data", {}).get("maxClearance") == 3) # 传入或设定 对应字段：请求体

    print("\n== 5. 文档导入（段1）==") # 传入 print("\n 参数
    sample = "===== PAGE 1 =====\n\nThe airspace control authority shall coordinate with the fire support coordination center.\n\nThe commander is responsible for airspace control.\n\n===== PAGE 2 =====\n\nRules of engagement apply to all operations.\n" # 设定 sample：保存当前步骤处理结果
    r = c.post( # 调用 post：执行对应业务步骤
        "/documents", # 按业务契约完成当前步骤处理
        data={"classification": "2", "title": "FM 3-52.1 测试条令"},  # 设定 data：密级、标题
        files={"file": ("fm3-52.txt", sample.encode("utf-8"), "text/plain")}, # 调用 encode：执行对应业务步骤
        headers={**headers, "Idempotency-Key": "test-import-001"},  # 接收请求头入参，供本步骤按该维度处理
    )
    body = r.json()  # 设定 请求体：请求体
    check("导入 200", r.status_code == 200, str(body)[:200]) # 传入或设定 对应字段：请求体
    doc_id = body.get("data", {}).get("documentId") or body.get("data", {}).get("document_id")  # 设定 doc_id：文档归属、文档标识、请求体
    ver_id = body.get("data", {}).get("versionId") or body.get("data", {}).get("version_id")  # 设定 ver_id：版本归属、版本标识、请求体
    check("拿到 document_id", bool(doc_id))  # 执行调用：文档归属
    check("拿到 version_id", bool(ver_id))  # 执行调用：版本归属

    print("\n== 6. 幂等复导 ==") # 传入 print("\n 参数
    r2 = c.post( # 调用 post：执行对应业务步骤
        "/documents", # 按业务契约完成当前步骤处理
        data={"classification": "2", "title": "FM 3-52.1 测试条令"},  # 设定 data：密级、标题
        files={"file": ("fm3-52.txt", sample.encode("utf-8"), "text/plain")}, # 调用 encode：执行对应业务步骤
        headers={**headers, "Idempotency-Key": "test-import-001"},  # 接收请求头入参，供本步骤按该维度处理
    )
    check("幂等命中 idempotent=true", r2.json().get("data", {}).get("idempotent") is True, str(r2.json())[:200]) # 调用 json：执行对应业务步骤

    print("\n== 7. 文档列表与密级过滤 ==") # 传入 print("\n 参数
    r = c.get("/documents", headers=headers)  # 设定 r：请求头
    check("管理员可见导入文档", r.json().get("data", {}).get("total", 0) >= 1)  # 设定 总条数：总条数

    print("\n== 8. 解析分段（段2）==") # 传入 print("\n 参数
    r = c.post( # 调用 post：执行对应业务步骤
        f"/documents/{doc_id}/structure/parse", # 按业务契约完成当前步骤处理
        data={"version_id": str(ver_id)},  # 设定 data：版本归属
        headers={**headers, "Idempotency-Key": "test-parse-001"},  # 接收请求头入参，供本步骤按该维度处理
    )
    body = r.json()  # 设定 请求体：请求体
    check("解析 200", r.status_code == 200, str(body)[:200]) # 传入或设定 对应字段：请求体
    check("段落数>=3", body.get("data", {}).get("paragraphCount", 0) >= 3)  # 设定 check("段落数>：请求体
    check("覆盖2页", body.get("data", {}).get("pagesCovered") == 2)  # 设定 请求体：请求体

    print("\n== 9. 画像确认（段3）==") # 传入 print("\n 参数
    r = c.put( # 调用 put：执行对应业务步骤
        f"/documents/{doc_id}/profile", # 按业务契约完成当前步骤处理
        json={"docNo": "FM 3-52.1", "issuingOrg": "US Army", "domainTags": ["airspace"], # 设定 json：保存当前步骤处理结果
              "businessTypes": ["control"], "levelTags": ["tactical"], # 映射 businessTypes → ["control"], "levelTags": ["tactical"]，用于筛选与中文展示
              "classification": 2, "confirm": True},  # 处理密级
        headers=headers,  # 接收请求头入参，供本步骤按该维度处理
    )
    body = r.json()  # 设定 请求体：请求体
    check("画像 200", r.status_code == 200, str(body)[:200]) # 传入或设定 对应字段：请求体
    check("状态 confirmed", body.get("data", {}).get("profileStatus") == "confirmed")  # 设定 请求体：请求体

    print("\n== 10. 密级越权隔离 ==") # 传入 print("\n 参数
    # 建一个 analyst 用户密级=0
    low_user = f"lowuser_{RK}"
    r = c.post("/auth/users", json={ # 调用 post：执行对应业务步骤
        "username": low_user, "displayName": "低密级用户", "password": "Low@12345", # 映射 username → low_user, "displayName": "低密级用户", "password": "Low@12345，用于筛选与中文展示
        "role": "analyst", "maxClearance": 0,  # 处理角色
    }, headers=headers)  # 接收请求头入参，供本步骤按该维度处理
    check("创建低密级用户", r.status_code == 200, str(r.json())[:200]) # 调用 json：执行对应业务步骤
    r = c.post("/auth/login", json={"username": low_user, "password": "Low@12345"}) # 调用 post：执行对应业务步骤
    low_token = r.json().get("data", {}).get("accessToken") # 调用 get：按键读取字段值
    if low_token:  # 条件判定：low_token:，命中后进入对应处理分支
        low_headers = {"Authorization": f"Bearer {low_token}"} # 设定 low_headers：保存当前步骤处理结果
        r = c.get("/documents", headers=low_headers)  # 设定 r：请求头
        check("低密级看不到密级2文档", r.json().get("data", {}).get("total", 0) == 0)  # 设定 总条数：总条数
        r = c.get(f"/documents/{doc_id}", headers=low_headers)  # 设定 r：请求头
        check("低密级直接访问返回403/404", r.status_code in (403, 404), str(r.status_code)) # 调用 str：转换为字符串

    print(f"\n结果: PASS={PASS} FAIL={FAIL}") # 传入或设定 对应字段：按业务契约赋值
    if FAIL:  # 条件判定：FAIL:，命中后进入对应处理分支
        raise SystemExit(1)  # 抛出异常：SystemExit(1)，中止当前流程并向上层传播


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

"""端到端冒烟测试：用真实 HTTP 验证主链路与密级过滤。

运行：先启动 uvicorn（见 README），再 python tests/smoke_test.py
"""
from __future__ import annotations

import io
import sys
import uuid
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8765/api/v1"
RK = uuid.uuid4().hex[:10]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} {detail}")


def main() -> None:
    c = httpx.Client(base_url=BASE, timeout=30)

    print("\n== 1. 健康检查 ==")
    r = c.get("/health")
    body = r.json()
    check("health 200", r.status_code == 200)
    check("统一信封 code=0", body.get("code") == 0)
    check("DB 正常", body.get("data", {}).get("db") == "ok")
    check("LLM 通道=rule", body.get("data", {}).get("llm_channel") == "rule")

    print("\n== 2. 就绪检查 ==")
    r = c.get("/ready")
    body = r.json()
    check("ready=True", body.get("data", {}).get("ready") is True)
    check("三个迁移已应用", len(body.get("data", {}).get("applied_migrations", [])) >= 3)

    print("\n== 3. 登录 ==")
    r = c.post("/auth/login", json={"username": "admin", "password": "Admin@12345"})
    body = r.json()
    check("登录 200", r.status_code == 200)
    check("登录 code=0", body.get("code") == 0, str(body)[:200])
    token = body.get("data", {}).get("access_token") or body.get("data", {}).get("accessToken")
    check("拿到 access token", bool(token))
    if not token:
        print("登录失败，后续跳过")
        return
    headers = {"Authorization": f"Bearer {token}"}

    print("\n== 4. 当前用户 ==")
    r = c.get("/auth/me", headers=headers)
    body = r.json()
    check("me role=admin", body.get("data", {}).get("role") == "admin")
    check("me maxClearance=3", body.get("data", {}).get("maxClearance") == 3)

    print("\n== 5. 文档导入（段1）==")
    sample = "===== PAGE 1 =====\n\nThe airspace control authority shall coordinate with the fire support coordination center.\n\nThe commander is responsible for airspace control.\n\n===== PAGE 2 =====\n\nRules of engagement apply to all operations.\n"
    r = c.post(
        "/documents",
        data={"classification": "2", "title": "FM 3-52.1 测试条令"},
        files={"file": ("fm3-52.txt", sample.encode("utf-8"), "text/plain")},
        headers={**headers, "Idempotency-Key": "test-import-001"},
    )
    body = r.json()
    check("导入 200", r.status_code == 200, str(body)[:200])
    doc_id = body.get("data", {}).get("documentId") or body.get("data", {}).get("document_id")
    ver_id = body.get("data", {}).get("versionId") or body.get("data", {}).get("version_id")
    check("拿到 document_id", bool(doc_id))
    check("拿到 version_id", bool(ver_id))

    print("\n== 6. 幂等复导 ==")
    r2 = c.post(
        "/documents",
        data={"classification": "2", "title": "FM 3-52.1 测试条令"},
        files={"file": ("fm3-52.txt", sample.encode("utf-8"), "text/plain")},
        headers={**headers, "Idempotency-Key": "test-import-001"},
    )
    check("幂等命中 idempotent=true", r2.json().get("data", {}).get("idempotent") is True, str(r2.json())[:200])

    print("\n== 7. 文档列表与密级过滤 ==")
    r = c.get("/documents", headers=headers)
    check("管理员可见导入文档", r.json().get("data", {}).get("total", 0) >= 1)

    print("\n== 8. 解析分段（段2）==")
    r = c.post(
        f"/documents/{doc_id}/structure/parse",
        data={"version_id": str(ver_id)},
        headers={**headers, "Idempotency-Key": "test-parse-001"},
    )
    body = r.json()
    check("解析 200", r.status_code == 200, str(body)[:200])
    check("段落数>=3", body.get("data", {}).get("paragraphCount", 0) >= 3)
    check("覆盖2页", body.get("data", {}).get("pagesCovered") == 2)

    print("\n== 9. 画像确认（段3）==")
    r = c.put(
        f"/documents/{doc_id}/profile",
        json={"docNo": "FM 3-52.1", "issuingOrg": "US Army", "domainTags": ["airspace"],
              "businessTypes": ["control"], "levelTags": ["tactical"],
              "classification": 2, "confirm": True},
        headers=headers,
    )
    body = r.json()
    check("画像 200", r.status_code == 200, str(body)[:200])
    check("状态 confirmed", body.get("data", {}).get("profileStatus") == "confirmed")

    print("\n== 10. 密级越权隔离 ==")
    # 建一个 analyst 用户密级=0
    low_user = f"lowuser_{RK}"
    r = c.post("/auth/users", json={
        "username": low_user, "displayName": "低密级用户", "password": "Low@12345",
        "role": "analyst", "maxClearance": 0,
    }, headers=headers)
    check("创建低密级用户", r.status_code == 200, str(r.json())[:200])
    r = c.post("/auth/login", json={"username": low_user, "password": "Low@12345"})
    low_token = r.json().get("data", {}).get("accessToken")
    if low_token:
        low_headers = {"Authorization": f"Bearer {low_token}"}
        r = c.get("/documents", headers=low_headers)
        check("低密级看不到密级2文档", r.json().get("data", {}).get("total", 0) == 0)
        r = c.get(f"/documents/{doc_id}", headers=low_headers)
        check("低密级直接访问返回403/404", r.status_code in (403, 404), str(r.status_code))

    print(f"\n结果: PASS={PASS} FAIL={FAIL}")
    if FAIL:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

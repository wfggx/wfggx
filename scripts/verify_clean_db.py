"""M8 生产验收：在全新库上跑完整流水线并断言 Go/No-Go=GO（§6.4 验证数据零残留）。

用法（服务需指向全新 DB）：
    # 1) 用全新库路径启动服务（设置 DB_PATH 环境变量）
    # 2) python scripts/ingest_doctrine.py --file scripts/sample_doctrine.txt --title "真实条令"
    # 3) python scripts/verify_clean_db.py --base http://127.0.0.1:8765/api/v1

本脚本只读验收报告，逐条打印门禁；全部通过返回 0，否则返回 1。
"""
from __future__ import annotations

import argparse
import httpx


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8765/api/v1")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", default="Admin@12345")
    args = ap.parse_args()

    c = httpx.Client(base_url=args.base, timeout=60)
    r = c.post("/auth/login", json={"username": args.user, "password": args.password})
    if r.status_code != 200:
        print("登录失败", r.text[:200]); return 1
    h = {"Authorization": f"Bearer {r.json()['data']['access_token']}"}

    r = c.get("/acceptance/report", headers=h)
    if r.status_code != 200:
        print("验收报告失败", r.text[:200]); return 1
    rep = r.json()["data"]

    print(f"=== 上线门禁 Go/No-Go: {rep['goNoGo']} ({rep['passed']}/{rep['total']}) ===")
    for chk in rep["checks"]:
        flag = "OK" if chk["passed"] else "NO"
        print(f"  [{flag}] {chk['name']}: {chk['detail']}")
    print(f"  北极星(可追溯已发布): {rep['northStar']}")
    return 0 if rep["goNoGo"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())

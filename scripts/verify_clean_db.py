"""M8 生产验收：在全新库上跑完整流水线并断言 Go/No-Go=GO（§6.4 验证数据零残留）。

用法（服务需指向全新 DB）：
    # 1) 用全新库路径启动服务（设置 DB_PATH 环境变量）
    # 2) python scripts/ingest_doctrine.py --file scripts/sample_doctrine.txt --title "真实条令"
    # 3) python scripts/verify_clean_db.py --base http://127.0.0.1:8765/api/v1

本脚本只读验收报告，逐条打印门禁；全部通过返回 0，否则返回 1。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import argparse  # 引入 argparse：提供本模块所需的基础能力
import httpx  # 引入 httpx：提供本模块所需的基础能力


def main() -> int: # 调用 main：执行对应业务步骤
    ap = argparse.ArgumentParser() # 调用 ArgumentParser：执行对应业务步骤
    ap.add_argument("--base", default="http://127.0.0.1:8765/api/v1") # 传入或设定 对应字段：后端接口客户端
    ap.add_argument("--user", default="admin") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--password", default="Admin@12345") # 调用 add_argument：执行对应业务步骤
    args = ap.parse_args() # 调用 parse_args：执行对应业务步骤

    c = httpx.Client(base_url=args.base, timeout=60) # 调用 Client：执行对应业务步骤
    r = c.post("/auth/login", json={"username": args.user, "password": args.password}) # 调用 post：执行对应业务步骤
    if r.status_code != 200:  # 条件判定：r.status_code != 200:，命中后进入对应处理分支
        print("登录失败", r.text[:200]); return 1 # 按业务契约完成当前步骤处理
    h = {"Authorization": f"Bearer {r.json()['data']['access_token']}"} # 调用 json：执行对应业务步骤

    r = c.get("/acceptance/report", headers=h)  # 设定 r：上线验收、请求头
    if r.status_code != 200:  # 条件判定：r.status_code != 200:，命中后进入对应处理分支
        print("验收报告失败", r.text[:200]); return 1 # 按业务契约完成当前步骤处理
    rep = r.json()["data"] # 调用 json：执行对应业务步骤

    print(f"=== 上线门禁 Go/No-Go: {rep['goNoGo']} ({rep['passed']}/{rep['total']}) ===")  # 设定 print(f"：总条数
    for chk in rep["checks"]:  # 遍历处理：chk in rep["checks"]:，逐项执行下方逻辑
        flag = "OK" if chk["passed"] else "NO" # 设定 flag：保存当前步骤处理结果
        print(f"  [{flag}] {chk['name']}: {chk['detail']}")  # 执行调用：名称
    print(f"  北极星(可追溯已发布): {rep['northStar']}") # 按业务契约完成当前步骤处理
    return 0 if rep["goNoGo"] == "GO" else 1 # 返回当前计算或渲染结果


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    raise SystemExit(main())  # 抛出异常：SystemExit(main())，中止当前流程并向上层传播

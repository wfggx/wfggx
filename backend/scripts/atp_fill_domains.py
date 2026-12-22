"""为 ATP 新沉淀的 227 条实例补真实领域归属（依据术语本身的 domain 字段，走 PATCH API）。"""
import json  # 引入 json：提供本模块所需的基础能力
import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
import urllib.request  # 引入 urllib.request：HTTP 请求封装
import urllib.error  # 引入 urllib.error：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端


def req(method, path, body=None, token=None):  # 定义 req：令牌、请求体
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None  # 设定 data：请求体
    h = {"Content-Type": "application/json"} # 设定 h：保存当前步骤处理结果
    if token:  # 条件判定：令牌，命中后进入对应处理分支
        h["Authorization"] = f"Bearer {token}" # 传入或设定 对应字段：令牌
    r = urllib.request.Request(BASE + path, data=data, headers=h, method=method)  # 设定 r：请求头、HTTP 请求封装
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(r, timeout=60) as resp:  # 上下文管理：HTTP 请求封装
            j = json.loads(resp.read().decode()) # 调用 decode：执行对应业务步骤
            return resp.status, j.get("data", j)  # 返回状态，作为本步骤输出
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return e.code, e.read().decode()[:300]  # 返回编码，作为本步骤输出


def main(): # 调用 main：执行对应业务步骤
    _, login = req("POST", "/auth/login", {"username": "admin", "password": "Admin@12345"}) # 调用 req：执行对应业务步骤
    token = login["access_token"]  # 设定 令牌：令牌

    conn = sqlite3.connect("data/kg_real.db") # 调用 connect：执行对应业务步骤
    conn.row_factory = sqlite3.Row # 传入或设定 对应字段：按业务契约赋值
    rows = conn.execute("""
        SELECT i.id AS iid, t.domain AS domain
        FROM instance i
        JOIN extraction_result r ON r.id = i.result_id
        JOIN term t ON t.id = json_extract(r.payload_json, '$.term_id')
        WHERE r.job_id = 12
    """).fetchall()
    print("待补归属实例", len(rows)) # 调用 len：获取集合长度

    ok, fail = 0, 0 # 传入 ok, fail 参数
    for row in rows:  # 遍历处理：row in rows:，逐项执行下方逻辑
        code, res = req("PATCH", f"/instances/{row['iid']}",  # 设定 编码：编码
                        {"domains": [row["domain"]]}, token)  # 处理领域来源集合、领域来源、令牌
        if code == 200:  # 条件判定：编码，命中后进入对应处理分支
            ok += 1  # 设定 ok +：ok += 1
        else:  # 兜底分支：上述条件均未命中时执行
            fail += 1 # 传入 fail + 参数
            if fail <= 3:  # 条件判定：fail <= 3:，命中后进入对应处理分支
                print("FAIL", row["iid"], code, res)  # 执行调用：编码
    print("补录完成", "ok", ok, "fail", fail) # 按业务契约完成当前步骤处理

    # 验证
    remain = conn.execute("""
        SELECT count(*) FROM instance i
        JOIN extraction_result r ON r.id = i.result_id
        WHERE r.job_id = 12
          AND i.id NOT IN (SELECT instance_id FROM instance_domain)
    """).fetchone()[0]
    print("仍无领域归属", remain) # 按业务契约完成当前步骤处理
    conn.close() # 调用 close：执行对应业务步骤


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

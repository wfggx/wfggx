"""为 ATP 新沉淀的 227 条实例补真实领域归属（依据术语本身的 domain 字段，走 PATCH API）。"""
import json
import sqlite3
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8765/api/v1"


def req(method, path, body=None, token=None):
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            j = json.loads(resp.read().decode())
            return resp.status, j.get("data", j)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def main():
    _, login = req("POST", "/auth/login", {"username": "admin", "password": "Admin@12345"})
    token = login["access_token"]

    conn = sqlite3.connect("data/kg_real.db")
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT i.id AS iid, t.domain AS domain
        FROM instance i
        JOIN extraction_result r ON r.id = i.result_id
        JOIN term t ON t.id = json_extract(r.payload_json, '$.term_id')
        WHERE r.job_id = 12
    """).fetchall()
    print("待补归属实例", len(rows))

    ok, fail = 0, 0
    for row in rows:
        code, res = req("PATCH", f"/instances/{row['iid']}",
                        {"domains": [row["domain"]]}, token)
        if code == 200:
            ok += 1
        else:
            fail += 1
            if fail <= 3:
                print("FAIL", row["iid"], code, res)
    print("补录完成", "ok", ok, "fail", fail)

    # 验证
    remain = conn.execute("""
        SELECT count(*) FROM instance i
        JOIN extraction_result r ON r.id = i.result_id
        WHERE r.job_id = 12
          AND i.id NOT IN (SELECT instance_id FROM instance_domain)
    """).fetchone()[0]
    print("仍无领域归属", remain)
    conn.close()


if __name__ == "__main__":
    main()

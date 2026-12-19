"""为 ATP 术语实例补真实本体节点挂接（依据 term_ontology_link 的真实语义映射，走 PATCH API）。"""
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
    # 每条新实例 -> term_id -> ontology_node_id（真实映射）
    rows = conn.execute("""
        SELECT i.id AS iid, l.ontology_node_id AS nid
        FROM instance i
        JOIN extraction_result r ON r.id = i.result_id
        JOIN term_ontology_link l ON l.term_id = json_extract(r.payload_json, '$.term_id')
        WHERE r.job_id = 12
    """).fetchall()
    print("可挂接实例", len(rows))
    ok, fail = 0, 0
    for row in rows:
        code, res = req("PATCH", f"/instances/{row['iid']}",
                        {"nodeLinks": [row["nid"]]}, token)
        if code == 200:
            ok += 1
        else:
            fail += 1
            if fail <= 3:
                print("FAIL", row["iid"], code, res)
    print("挂接完成 ok", ok, "fail", fail)
    remain = conn.execute("""
        SELECT count(*) FROM instance i
        JOIN extraction_result r ON r.id = i.result_id
        WHERE r.job_id = 12
          AND i.id NOT IN (SELECT instance_id FROM instance_node_link)
    """).fetchone()[0]
    print("仍无节点挂接", remain)
    conn.close()


if __name__ == "__main__":
    main()

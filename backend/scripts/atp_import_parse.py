"""走系统 HTTP API 导入并解析 ATP 3-21.21 条令 TXT（真实数据，不直接写库）。"""
import json
import urllib.request
import urllib.error
import uuid
from pathlib import Path

BASE = "http://127.0.0.1:8765/api/v1"
USER = "admin"
PWD = "Admin@12345"
TXT = Path("data/ATP_3-21-21_SBCT_步兵营_真实条令.txt")
TITLE = "ATP 3-21.21 斯特赖克旅战斗队步兵营（SBCT Infantry Battalion）"


def unwrap(j):
    """系统统一 ok() 包装：{code,data,message}。"""
    if isinstance(j, dict) and "code" in j and "data" in j:
        return j["data"]
    return j


def req(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=240) as resp:
            return resp.status, unwrap(json.loads(resp.read().decode()))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:800]


def multipart(path, fields, file_path, token):
    boundary = "----WB" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        )
    raw = file_path.read_bytes()
    parts.append(
        (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
         f"filename=\"{file_path.name}\"\r\nContent-Type: text/plain\r\n\r\n").encode()
        + raw + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)
    r = urllib.request.Request(
        BASE + path, data=body, method="POST",
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    try:
        with urllib.request.urlopen(r, timeout=300) as resp:
            return resp.status, unwrap(json.loads(resp.read().decode()))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:800]


def main():
    code, res = req("POST", "/auth/login", {"username": USER, "password": PWD})
    print("LOGIN", code, list(res.keys()) if isinstance(res, dict) else res)
    if code != 200:
        raise SystemExit(1)
    token = res.get("access_token") or res.get("accessToken")
    if not token:
        raise SystemExit("no token in " + str(res))

    code, res = multipart("/documents", {"title": TITLE, "classification": "0"}, TXT, token)
    print("IMPORT", code, json.dumps(res, ensure_ascii=False)[:500])
    if code not in (200, 201):
        raise SystemExit(1)
    doc_id = res.get("documentId") or res.get("document_id")
    ver_id = res.get("versionId") or res.get("version_id")
    print("DOC_ID", doc_id, "VER_ID", ver_id, "idempotent", res.get("idempotent"))

    if not ver_id:
        code, d = req("GET", f"/documents/{doc_id}", token=token)
        print("DOC DETAIL", code, json.dumps(d, ensure_ascii=False)[:400])
        ver_id = d.get("versionId") or d.get("version_id")

    # version_id 是 form 字段，幂等键走 header
    boundary = "----WB" + uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"version_id\"\r\n\r\n"
            f"{ver_id}\r\n--{boundary}--\r\n").encode()
    pr = urllib.request.Request(
        BASE + f"/documents/{doc_id}/structure/parse", data=body, method="POST",
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": f"multipart/form-data; boundary={boundary}",
                 "Idempotency-Key": "atp-32121-parse-v1"},
    )
    try:
        with urllib.request.urlopen(pr, timeout=300) as resp:
            parse_code, res = resp.status, unwrap(json.loads(resp.read().decode()))
    except urllib.error.HTTPError as e:
        parse_code, res = e.code, e.read().decode()[:800]
    code = parse_code
    print("PARSE", code, json.dumps(res, ensure_ascii=False)[:600])
    if code != 200:
        raise SystemExit(1)

    code, res = req("GET", f"/documents/{doc_id}/paragraphs?limit=3", token=token)
    print("PARAGRAPHS", code, json.dumps(res, ensure_ascii=False)[:600])
    with open("data/atp_import_result.json", "w", encoding="utf-8") as f:
        json.dump({"docId": doc_id, "verId": ver_id, "parse": res}, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()

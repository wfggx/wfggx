"""ATP 3-21.21 段3-5：画像确认 → 术语对齐 → 通用抽取 → 术语定向抽取（走真实 API）。"""
import json
import time
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8765/api/v1"
DOC_ID = 3
VER_ID = 3


def unwrap(j):
    if isinstance(j, dict) and "code" in j and "data" in j:
        return j["data"]
    return j


def req(method, path, body=None, token=None, headers=None):
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    if headers:
        h.update(headers)
    r = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=300) as resp:
            return resp.status, unwrap(json.loads(resp.read().decode()))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:600]


def main():
    code, res = req("POST", "/auth/login", {"username": "admin", "password": "Admin@12345"})
    token = res["access_token"]
    print("LOGIN ok")

    # 段3 画像确认
    profile = {
        "docNo": "ATP 3-21.21", "revisionNo": None,
        "issuingOrg": "美国陆军部", "effectiveFrom": "2016-03-22", "effectiveTo": None,
        "domainTags": ["机动", "步兵营", "SBCT"], "businessTypes": ["作战条令"],
        "levelTags": ["战术"], "classification": 0, "confirm": True,
    }
    code, res = req("PUT", f"/documents/{DOC_ID}/profile", profile, token)
    print("PROFILE", code, json.dumps(res, ensure_ascii=False)[:300])

    # 段4 术语对齐
    code, res = req("POST", f"/documents/{DOC_ID}/term-alignment/analyze", {}, token,
                    {"Idempotency-Key": "atp-32121-align-v1"})
    print("ALIGN", code, json.dumps(res, ensure_ascii=False)[:400])
    code, al = req("GET", f"/documents/{DOC_ID}/term-alignment?page=1&limit=5", token=token)
    print("ALIGN LIST", code, json.dumps(al, ensure_ascii=False)[:500])

    # 段5 通用要素抽取（异步）
    code, res = req("POST", "/extraction/jobs",
                    {"documentId": DOC_ID, "versionId": VER_ID}, token,
                    {"Idempotency-Key": "atp-32121-extract-v1"})
    print("EXTRACT JOB", code, json.dumps(res, ensure_ascii=False)[:300])
    jid = res.get("jobId") or res.get("job_id") if isinstance(res, dict) else None
    if jid:
        for _ in range(60):
            _, j = req("GET", f"/extraction/jobs/{jid}", token=token)
            st = j.get("status") if isinstance(j, dict) else None
            if st in ("done", "failed"):
                break
            time.sleep(2)
        print("EXTRACT STATUS", st, json.dumps(j.get("progress"), ensure_ascii=False)[:300] if isinstance(j, dict) else "")
        _, rr = req("GET", f"/extraction/jobs/{jid}/results", token=token)
        print("EXTRACT RESULTS total", rr.get("total") if isinstance(rr, dict) else rr)

    # 段5 术语定向抽取：取术语库中文主名
    _, terms_res = req("GET", "/terms?limit=30", token=token)
    terms = terms_res.get("items", []) if isinstance(terms_res, dict) else []
    surfaces = [t.get("canonical") for t in terms if t.get("canonical")][:20]
    print("TERMS picked", len(surfaces), surfaces[:5])
    code, res = req("POST", "/term-extraction/jobs",
                    {"documentId": DOC_ID, "versionId": VER_ID, "terms": surfaces}, token,
                    {"Idempotency-Key": "atp-32121-term-extract-v1"})
    print("TERM EXTRACT", code, json.dumps(res, ensure_ascii=False)[:400])
    tid = res.get("jobId") or res.get("job_id") if isinstance(res, dict) else None
    items = []
    if tid:
        _, tr = req("GET", f"/term-extraction/jobs/{tid}/results", token=token)
        items = tr.get("items", []) if isinstance(tr, dict) else []
        print("TERM RESULTS", len(items), [ (i.get('term'), i.get('label'), i.get('pageNo')) for i in items[:5] ])

    with open("data/atp_enrich_result.json", "w", encoding="utf-8") as f:
        json.dump({"docId": DOC_ID, "align": al if isinstance(al, dict) else str(al),
                   "termSurfaces": surfaces,
                   "termSample": items[:8] if isinstance(items, list) else []},
                  f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()

"""知识加工线走查：真实库 + API 核对（只读 + 错误边界，不写业务数据）。"""
from __future__ import annotations

import json
import sqlite3
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE = "http://127.0.0.1:8765/api/v1"
ROOT = Path(__file__).resolve().parents[2]
DB = ROOT.parent / "backend" / "data" / "kg_real.db"
OUT = Path(__file__).with_name("pm-api-results.json")


def request(method: str, path: str, *, token: str | None = None, body=None,
            headers: dict | None = None, multipart: tuple[str, bytes, str] | None = None):
    h = dict(headers or {})
    if token:
        h["Authorization"] = "Bearer " + token
    data = None
    if multipart is not None:
        field, content, filename = multipart
        boundary = "----pmwalk" + uuid.uuid4().hex
        h["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        data = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode() + content + (
            f"\r\n--{boundary}\r\n"
            'Content-Disposition: form-data; name="classification"\r\n\r\n0\r\n'
            f"--{boundary}--\r\n"
        ).encode()
    elif body is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(body, ensure_ascii=False).encode()
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = raw[:500]
        return e.code, parsed
    except Exception as e:  # noqa: BLE001
        return -1, {"error": repr(e)}


def db_counts(conn: sqlite3.Connection) -> dict:
    tables = ["document", "paragraph", "translation", "term", "instance",
              "ontology_node", "instance_relation", "audit_log",
              "extraction_job", "extraction_result", "term_alignment_candidate",
              "review_decision", "document_relation", "term_extraction_job"]
    out = {}
    for t in tables:
        out[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    out["document_active"] = conn.execute(
        "SELECT COUNT(*) FROM document WHERE deleted_at IS NULL").fetchone()[0]
    out["document_deleted"] = conn.execute(
        "SELECT COUNT(*) FROM document WHERE deleted_at IS NOT NULL").fetchone()[0]
    return out


def main() -> None:
    r: dict = {}
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    r["db_counts"] = db_counts(conn)
    r["db_documents"] = [dict(x) for x in conn.execute(
        "SELECT id,title,classification,page_count,deleted_at FROM document ORDER BY id")]
    r["db_translation_by_doc"] = [dict(x) for x in conn.execute(
        "SELECT document_id,status,COUNT(*) n FROM translation GROUP BY document_id,status ORDER BY document_id,status")]
    r["db_alignment_by_doc"] = [dict(x) for x in conn.execute(
        "SELECT version_id,decision,COUNT(*) n FROM term_alignment_candidate GROUP BY version_id,decision ORDER BY version_id,decision")]
    r["db_job1"] = dict(conn.execute(
        "SELECT id,document_id,version_id,status,progress_json FROM extraction_job WHERE id=1").fetchone())
    r["db_job1_result_count"] = conn.execute(
        "SELECT COUNT(*) FROM extraction_result WHERE job_id=1").fetchone()[0]

    status, login = request("POST", "/auth/login",
                            body={"username": "admin", "password": "Admin@12345"})
    r["login"] = {"status": status, "code": (login or {}).get("code")}
    token = (login or {}).get("data", {}).get("access_token")
    if not token:
        OUT.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        print("LOGIN FAILED")
        return

    def get(path, key):
        st, data = request("GET", path, token=token)
        r[key] = {"status": st, "data": data}
        return data

    get("/health", "health")
    get("/documents?page=1&limit=100", "documents")
    get("/documents/1", "doc1")
    get("/documents/1/attributes", "doc1_attributes")
    get("/documents/1/profile", "doc1_profile")
    get("/documents/1/paragraphs?page=1&limit=3", "doc1_paragraphs_p1")
    get("/documents/1/paragraphs?page=472&limit=5", "doc1_paragraphs_last")
    get("/documents/1/paragraphs?page=999999&limit=5", "doc1_paragraphs_oob")
    get("/documents/1/translations?page=1&limit=3", "doc1_translations")
    get("/documents/1/translations/compare?page=1&limit=3", "doc1_compare_p1")
    get("/documents/1/translations/compare?page=12&limit=200", "doc1_compare_p12")
    get("/documents/1/relations", "doc1_relations")
    get("/extraction/jobs/1", "job1")
    get("/extraction/jobs/1/results?page=1&limit=50", "job1_results_p1")
    get("/extraction/jobs/1/results?page=5&limit=50", "job1_results_p5")
    get("/term-extraction/jobs/1/results", "term_job1_results")
    get("/documents/1/term-alignment?page=1&limit=20", "alignment_doc1")
    get("/documents/1/term-alignment?page=1&limit=20&match_type=new", "alignment_doc1_new")
    get("/terms?page=1&limit=3", "terms")

    st, data = request("POST", "/documents/1/delete-impact", token=token, body={})
    r["doc1_delete_impact"] = {"status": st, "data": data}

    # 错误边界：不写业务数据
    cases = {
        "doc_not_found": ("GET", "/documents/999999", None, None),
        "paragraph_bad_doc": ("GET", "/documents/999999/paragraphs", None, None),
        "translation_bad_id": ("PUT", "/documents/1/translations/999999",
                               {"translatedText": "x", "status": "approved"}, None),
        "parse_bad_version": ("POST", "/documents/1/structure/parse", None, None),
        "upload_bad_ext": ("POST", "/documents", None,
                           ("file", b"# test", "walkthrough.md")),
        "extraction_bad_version": ("POST", "/extraction/jobs",
                                   {"documentId": 1, "versionId": 999999}, None),
        "alignment_merge_decision": ("POST", "/term-alignment/1/decision",
                                     {"decision": "merge", "note": "walkthrough"}, None),
        "alignment_bad_candidate": ("POST", "/term-alignment/999999/decision",
                                    {"decision": "approved"}, None),
    }
    r["error_cases"] = {}
    extra = {"Idempotency-Key": uuid.uuid4().hex}
    for name, (method, path, body, mp) in cases.items():
        headers = extra if method == "POST" and path in ("/extraction/jobs", "/documents",
                                                          "/documents/1/structure/parse") else None
        st, data = request(method, path, token=token, body=body,
                           headers=headers, multipart=mp)
        r["error_cases"][name] = {
            "status": st,
            "code": data.get("code") if isinstance(data, dict) else None,
            "message": data.get("message") if isinstance(data, dict) else str(data)[:200],
        }

    # 真实数据一致性核对
    api_docs = (r["documents"].get("data") or {}).get("data", {})
    api_doc1 = (r["doc1"].get("data") or {}).get("data", {})
    api_trans = (r["doc1_translations"].get("data") or {}).get("data", {})
    api_compare = (r["doc1_compare_p1"].get("data") or {}).get("data", {})
    api_paras = (r["doc1_paragraphs_p1"].get("data") or {}).get("data", {})
    api_align = (r["alignment_doc1"].get("data") or {}).get("data", {})
    api_job1 = (r["job1_results_p1"].get("data") or {}).get("data", {})
    db_total_trans = conn.execute(
        "SELECT COUNT(*) FROM translation WHERE document_id=1").fetchone()[0]
    first_para = conn.execute(
        "SELECT id,text FROM paragraph WHERE document_id=1 ORDER BY para_index LIMIT 1").fetchone()
    first_trans = conn.execute(
        "SELECT para_id,source_text,translated_text FROM translation WHERE document_id=1 ORDER BY id LIMIT 1").fetchone()
    r["consistency"] = {
        "api_active_docs_vs_db": [api_docs.get("total"), r["db_counts"]["document_active"]],
        "api_doc1_translation_count_vs_db": [api_doc1.get("translationCount"), db_total_trans],
        "api_translation_total_vs_db": [api_trans.get("total"), db_total_trans],
        "api_paragraph_total_vs_db": [
            api_paras.get("total"),
            conn.execute("SELECT COUNT(*) FROM paragraph WHERE document_id=1").fetchone()[0]],
        "api_compare_total_vs_db": [
            api_compare.get("total"),
            conn.execute("SELECT COUNT(*) FROM paragraph WHERE document_id=1").fetchone()[0]],
        "api_alignment_total_vs_db": [
            api_align.get("total"),
            conn.execute("SELECT COUNT(*) FROM term_alignment_candidate WHERE version_id=1").fetchone()[0]],
        "api_job1_result_total_vs_db": [api_job1.get("total"), r["db_job1_result_count"]],
        "first_paragraph_db": dict(first_para) if first_para else None,
        "first_translation_db": dict(first_trans) if first_trans else None,
        "first_compare_item": (api_compare.get("items") or [{}])[0],
    }

    conn.close()
    OUT.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "db_counts": r["db_counts"],
        "api_active_docs": api_docs.get("total"),
        "api_doc1_translation_count": api_doc1.get("translationCount"),
        "api_compare_total": api_compare.get("total"),
        "api_job1_result_total": api_job1.get("total"),
        "api_alignment_total": api_align.get("total"),
        "error_cases": r["error_cases"],
        "output": str(OUT),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

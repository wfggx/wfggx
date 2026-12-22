"""知识加工线走查：真实库 + API 核对（只读 + 错误边界，不写业务数据）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
import urllib.error  # 引入 urllib.error：提供本模块所需的基础能力
import urllib.request  # 引入 urllib.request：HTTP 请求封装
import uuid  # 引入 uuid：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
ROOT = Path(__file__).resolve().parents[2] # 定义模块级常量 ROOT，约束处理边界
DB = ROOT.parent / "backend" / "data" / "kg_real.db" # 定义模块级常量 DB，约束处理边界
OUT = Path(__file__).with_name("pm-api-results.json")  # 设定 OUT：后端接口客户端


def request(method: str, path: str, *, token: str | None = None, body=None,  # 定义 request：HTTP 请求封装、令牌、请求体
            headers: dict | None = None, multipart: tuple[str, bytes, str] | None = None):  # 设定 请求头：请求头
    h = dict(headers or {})  # 设定 h：请求头
    if token:  # 条件判定：令牌，命中后进入对应处理分支
        h["Authorization"] = "Bearer " + token # 传入或设定 对应字段：令牌
    data = None # 设定 data：保存当前步骤处理结果
    if multipart is not None:  # 条件判定：multipart is not None:，命中后进入对应处理分支
        field, content, filename = multipart # 传入或设定 对应字段：按业务契约赋值
        boundary = "----pmwalk" + uuid.uuid4().hex # 调用 uuid4：执行对应业务步骤
        h["Content-Type"] = f"multipart/form-data; boundary={boundary}" # 传入或设定 对应字段：按业务契约赋值
        data = ( # 设定 data：保存当前步骤处理结果
            f"--{boundary}\r\n" # 按业务契约完成当前步骤处理
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'  # 设定 名称：名称
            "Content-Type: application/octet-stream\r\n\r\n" # 按业务契约完成当前步骤处理
        ).encode() + content + ( # 调用 encode：执行对应业务步骤
            f"\r\n--{boundary}\r\n" # 按业务契约完成当前步骤处理
            'Content-Disposition: form-data; name="classification"\r\n\r\n0\r\n'  # 设定 名称：密级
            f"--{boundary}--\r\n" # 按业务契约完成当前步骤处理
        ).encode() # 调用 encode：执行对应业务步骤
    elif body is not None:  # 条件判定：请求体，命中后进入对应处理分支
        h["Content-Type"] = "application/json" # 传入或设定 对应字段：按业务契约赋值
        data = json.dumps(body, ensure_ascii=False).encode()  # 设定 data：请求体
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)  # 设定 req：请求头、HTTP 请求封装
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(req, timeout=60) as resp:  # 上下文管理：HTTP 请求封装
            raw = resp.read().decode("utf-8", "replace") # 调用 decode：执行对应业务步骤
            return resp.status, json.loads(raw) if raw else None  # 返回状态，作为本步骤输出
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        raw = e.read().decode("utf-8", "replace") # 调用 decode：执行对应业务步骤
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            parsed = json.loads(raw) if raw else None # 调用 loads：解析 JSON 文本为对象
        except json.JSONDecodeError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            parsed = raw[:500] # 设定 parsed：保存当前步骤处理结果
        return e.code, parsed  # 返回编码，作为本步骤输出
    except Exception as e:  # noqa: BLE001
        return -1, {"error": repr(e)} # 调用 repr：执行对应业务步骤


def db_counts(conn: sqlite3.Connection) -> dict: # 调用 db_counts：执行对应业务步骤
    tables = ["document", "paragraph", "translation", "term", "instance",  # 设定 tables：译文、浏览器文档对象、知识实例
              "ontology_node", "instance_relation", "audit_log",  # 记录审计：实例关系表、本体节点表、审计日志表
              "extraction_job", "extraction_result", "term_alignment_candidate",  # 处理抽取候选结果表、抽取任务表
              "review_decision", "document_relation", "term_extraction_job"]  # 处理文档关系表
    out = {} # 设定 out：保存当前步骤处理结果
    for t in tables:  # 遍历处理：t in tables:，逐项执行下方逻辑
        out[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] # 调用 fetchone：执行对应业务步骤
    out["document_active"] = conn.execute( # 调用 execute：执行数据库语句
        "SELECT COUNT(*) FROM document WHERE deleted_at IS NULL").fetchone()[0]  # 处理软删除时间、浏览器文档对象
    out["document_deleted"] = conn.execute( # 调用 execute：执行数据库语句
        "SELECT COUNT(*) FROM document WHERE deleted_at IS NOT NULL").fetchone()[0]  # 处理软删除时间、浏览器文档对象
    return out # 返回当前计算或渲染结果


def main() -> None: # 调用 main：执行对应业务步骤
    r: dict = {} # 接口入参 r，由调用方按契约传入
    conn = sqlite3.connect(DB) # 调用 connect：执行对应业务步骤
    conn.row_factory = sqlite3.Row # 传入或设定 对应字段：按业务契约赋值
    r["db_counts"] = db_counts(conn) # 调用 db_counts：执行对应业务步骤
    r["db_documents"] = [dict(x) for x in conn.execute( # 调用 execute：执行数据库语句
        "SELECT id,title,classification,page_count,deleted_at FROM document ORDER BY id")]  # 处理密级、软删除时间、浏览器文档对象、标题
    r["db_translation_by_doc"] = [dict(x) for x in conn.execute( # 调用 execute：执行数据库语句
        "SELECT document_id,status,COUNT(*) n FROM translation GROUP BY document_id,status ORDER BY document_id,status")]  # 处理文档归属、译文、状态
    r["db_alignment_by_doc"] = [dict(x) for x in conn.execute( # 调用 execute：执行数据库语句
        "SELECT version_id,decision,COUNT(*) n FROM term_alignment_candidate GROUP BY version_id,decision ORDER BY version_id,decision")]  # 处理版本归属
    r["db_job1"] = dict(conn.execute( # 调用 execute：执行数据库语句
        "SELECT id,document_id,version_id,status,progress_json FROM extraction_job WHERE id=1").fetchone())  # 设定 抽取任务表、文档归属：抽取任务表、文档归属
    r["db_job1_result_count"] = conn.execute( # 调用 execute：执行数据库语句
        "SELECT COUNT(*) FROM extraction_result WHERE job_id=1").fetchone()[0]  # 设定 抽取候选结果表：抽取候选结果表

    status, login = request("POST", "/auth/login",  # 设定 状态：HTTP 请求封装
                            body={"username": "admin", "password": "Admin@12345"})  # 设定 请求体：请求体
    r["login"] = {"status": status, "code": (login or {}).get("code")}  # 设定 r["login"]：状态、编码
    token = (login or {}).get("data", {}).get("access_token")  # 设定 令牌：令牌
    if not token:  # 条件判定：令牌，命中后进入对应处理分支
        OUT.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
        print("LOGIN FAILED") # 按业务契约完成当前步骤处理
        return  # 处理return

    def get(path, key): # 调用 get：按键读取字段值
        st, data = request("GET", path, token=token)  # 设定 st, data：HTTP 请求封装、令牌
        r[key] = {"status": st, "data": data}  # 设定 r[key]：状态
        return data # 返回当前计算或渲染结果

    get("/health", "health") # 调用 get：按键读取字段值
    get("/documents?page=1&limit=100", "documents")  # 设定 页码：分页上限
    get("/documents/1", "doc1") # 调用 get：按键读取字段值
    get("/documents/1/attributes", "doc1_attributes") # 调用 get：按键读取字段值
    get("/documents/1/profile", "doc1_profile") # 调用 get：按键读取字段值
    get("/documents/1/paragraphs?page=1&limit=3", "doc1_paragraphs_p1")  # 设定 页码：分页上限
    get("/documents/1/paragraphs?page=472&limit=5", "doc1_paragraphs_last")  # 设定 页码：分页上限
    get("/documents/1/paragraphs?page=999999&limit=5", "doc1_paragraphs_oob")  # 设定 页码：分页上限
    get("/documents/1/translations?page=1&limit=3", "doc1_translations")  # 设定 页码：分页上限
    get("/documents/1/translations/compare?page=1&limit=3", "doc1_compare_p1")  # 设定 页码：分页上限
    get("/documents/1/translations/compare?page=12&limit=200", "doc1_compare_p12")  # 设定 页码：分页上限
    get("/documents/1/relations", "doc1_relations") # 调用 get：按键读取字段值
    get("/extraction/jobs/1", "job1")  # 执行调用：要素抽取
    get("/extraction/jobs/1/results?page=1&limit=50", "job1_results_p1")  # 设定 要素抽取、页码：分页上限
    get("/extraction/jobs/1/results?page=5&limit=50", "job1_results_p5")  # 设定 要素抽取、页码：分页上限
    get("/term-extraction/jobs/1/results", "term_job1_results")  # 执行调用：要素抽取、运行术语库
    get("/documents/1/term-alignment?page=1&limit=20", "alignment_doc1")  # 设定 术语对齐、运行术语库：分页上限
    get("/documents/1/term-alignment?page=1&limit=20&match_type=new", "alignment_doc1_new")  # 设定 术语对齐、运行术语库：分页上限
    get("/terms?page=1&limit=3", "terms")  # 设定 页码：分页上限

    st, data = request("POST", "/documents/1/delete-impact", token=token, body={})  # 设定 st, data：HTTP 请求封装、影响分析、令牌
    r["doc1_delete_impact"] = {"status": st, "data": data} # 传入或设定 对应字段：状态

    # 错误边界：不写业务数据
    cases = {
        "doc_not_found": ("GET", "/documents/999999", None, None), # 映射 doc_not_found → ("GET", "/documents/999999", None, None)，用于筛选与中文展示
        "paragraph_bad_doc": ("GET", "/documents/999999/paragraphs", None, None), # 映射 paragraph_bad_doc → ("GET", "/documents/999999/paragraphs", None, None)，用于筛选与中文展示
        "translation_bad_id": ("PUT", "/documents/1/translations/999999", # 映射 translation_bad_id → ("PUT", "/documents/1/translations/999999，用于筛选与中文展示
                               {"translatedText": "x", "status": "approved"}, None),  # 处理状态
        "parse_bad_version": ("POST", "/documents/1/structure/parse", None, None), # 映射 parse_bad_version → ("POST", "/documents/1/structure/parse", None, None)，用于筛选与中文展示
        "upload_bad_ext": ("POST", "/documents", None, # 映射 upload_bad_ext → ("POST", "/documents", None，用于筛选与中文展示
                           ("file", b"# test", "walkthrough.md")), # 按业务契约完成当前步骤处理
        "extraction_bad_version": ("POST", "/extraction/jobs",  # 处理要素抽取
                                   {"documentId": 1, "versionId": 999999}, None),  # 处理文档标识、版本标识
        "alignment_merge_decision": ("POST", "/term-alignment/1/decision",  # 处理术语对齐、运行术语库
                                     {"decision": "merge", "note": "walkthrough"}, None), # 按业务契约完成当前步骤处理
        "alignment_bad_candidate": ("POST", "/term-alignment/999999/decision",  # 处理术语对齐、运行术语库
                                    {"decision": "approved"}, None), # 按业务契约完成当前步骤处理
    }
    r["error_cases"] = {} # 传入或设定 对应字段：按业务契约赋值
    extra = {"Idempotency-Key": uuid.uuid4().hex} # 调用 uuid4：执行对应业务步骤
    for name, (method, path, body, mp) in cases.items():  # 遍历处理：数据条目、名称、请求体，逐项执行下方逻辑
        headers = extra if method == "POST" and path in ("/extraction/jobs", "/documents",  # 设定 请求头：要素抽取
                                                          "/documents/1/structure/parse") else None # 按业务契约完成当前步骤处理
        st, data = request(method, path, token=token, body=body,  # 设定 st, data：HTTP 请求封装、令牌、请求体
                           headers=headers, multipart=mp)  # 接收请求头入参，供本步骤按该维度处理
        r["error_cases"][name] = {  # 设定 名称：名称
            "status": st,  # 处理状态
            "code": data.get("code") if isinstance(data, dict) else None,  # 处理编码
            "message": data.get("message") if isinstance(data, dict) else str(data)[:200], # 映射 message → data.get("message") if isinstance(data, dict) else str(data)[:200]，用于筛选与中文展示
        }

    # 真实数据一致性核对
    api_docs = (r["documents"].get("data") or {}).get("data", {})
    api_doc1 = (r["doc1"].get("data") or {}).get("data", {}) # 调用 get：按键读取字段值
    api_trans = (r["doc1_translations"].get("data") or {}).get("data", {}) # 调用 get：按键读取字段值
    api_compare = (r["doc1_compare_p1"].get("data") or {}).get("data", {}) # 调用 get：按键读取字段值
    api_paras = (r["doc1_paragraphs_p1"].get("data") or {}).get("data", {}) # 调用 get：按键读取字段值
    api_align = (r["alignment_doc1"].get("data") or {}).get("data", {}) # 调用 get：按键读取字段值
    api_job1 = (r["job1_results_p1"].get("data") or {}).get("data", {}) # 调用 get：按键读取字段值
    db_total_trans = conn.execute( # 调用 execute：执行数据库语句
        "SELECT COUNT(*) FROM translation WHERE document_id=1").fetchone()[0]  # 设定 文档归属、译文：文档归属、译文
    first_para = conn.execute( # 调用 execute：执行数据库语句
        "SELECT id,text FROM paragraph WHERE document_id=1 ORDER BY para_index LIMIT 1").fetchone()  # 设定 文档归属：文档归属
    first_trans = conn.execute( # 调用 execute：执行数据库语句
        "SELECT para_id,source_text,translated_text FROM translation WHERE document_id=1 ORDER BY id LIMIT 1").fetchone()  # 设定 文档归属、译文：文档归属、译文
    r["consistency"] = { # 传入或设定 对应字段：按业务契约赋值
        "api_active_docs_vs_db": [api_docs.get("total"), r["db_counts"]["document_active"]],  # 处理总条数
        "api_doc1_translation_count_vs_db": [api_doc1.get("translationCount"), db_total_trans], # 映射 api_doc1_translation_count_vs_db → [api_doc1.get("translationCount"), db_total_trans]，用于筛选与中文展示
        "api_translation_total_vs_db": [api_trans.get("total"), db_total_trans],  # 处理总条数
        "api_paragraph_total_vs_db": [ # 映射 api_paragraph_total_vs_db → [，用于筛选与中文展示
            api_paras.get("total"),  # 处理总条数
            conn.execute("SELECT COUNT(*) FROM paragraph WHERE document_id=1").fetchone()[0]],  # 设定 文档归属：文档归属
        "api_compare_total_vs_db": [ # 映射 api_compare_total_vs_db → [，用于筛选与中文展示
            api_compare.get("total"),  # 处理总条数
            conn.execute("SELECT COUNT(*) FROM paragraph WHERE document_id=1").fetchone()[0]],  # 设定 文档归属：文档归属
        "api_alignment_total_vs_db": [ # 映射 api_alignment_total_vs_db → [，用于筛选与中文展示
            api_align.get("total"),  # 处理总条数
            conn.execute("SELECT COUNT(*) FROM term_alignment_candidate WHERE version_id=1").fetchone()[0]],  # 设定 版本归属：版本归属
        "api_job1_result_total_vs_db": [api_job1.get("total"), r["db_job1_result_count"]],  # 处理总条数
        "first_paragraph_db": dict(first_para) if first_para else None, # 映射 first_paragraph_db → dict(first_para) if first_para else None，用于筛选与中文展示
        "first_translation_db": dict(first_trans) if first_trans else None, # 映射 first_translation_db → dict(first_trans) if first_trans else None，用于筛选与中文展示
        "first_compare_item": (api_compare.get("items") or [{}])[0],  # 处理数据条目
    }

    conn.close() # 调用 close：执行对应业务步骤
    OUT.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
    print(json.dumps({ # 调用 dumps：将对象序列化为 JSON
        "db_counts": r["db_counts"], # 映射 db_counts → r["db_counts"]，用于筛选与中文展示
        "api_active_docs": api_docs.get("total"),  # 处理总条数
        "api_doc1_translation_count": api_doc1.get("translationCount"), # 映射 api_doc1_translation_count → api_doc1.get("translationCount")，用于筛选与中文展示
        "api_compare_total": api_compare.get("total"),  # 处理总条数
        "api_job1_result_total": api_job1.get("total"),  # 处理总条数
        "api_alignment_total": api_align.get("total"),  # 处理总条数
        "error_cases": r["error_cases"], # 映射 error_cases → r["error_cases"]，用于筛选与中文展示
        "output": str(OUT), # 映射 output → str(OUT)，用于筛选与中文展示
    }, ensure_ascii=False, indent=2)) # 传入 }, ensure_ascii 参数


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

"""M33 真实案例端到端走查：ADRP 1-03（文档 1）按系统流程真实引接。

全部通过真实 HTTP API 执行：
1. 画像确认 PUT /api/v1/documents/1/profile
2. 创建抽取任务 POST /api/v1/extraction/jobs（Idempotency-Key）
3. 轮询任务状态与进度
4. 拉取抽取结果并统计符合率、六类要素、DM2 数据组分布
5. 按高置信且 conforms 的真实候选逐条复核采纳（decision=approve），写入正式实例
6. 输出系统各功能反馈核验报告
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
import time  # 引入 time：提供本模块所需的基础能力
import urllib.error  # 引入 urllib.error：提供本模块所需的基础能力
import urllib.request  # 引入 urllib.request：HTTP 请求封装
from collections import Counter  # 引入 collections：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

ROOT = Path(__file__).resolve().parents[1] # 定义模块级常量 ROOT，约束处理边界
sys.path.insert(0, str(ROOT / "backend")) # 调用 str：转换为字符串
from app.core.security import create_access_token  # 引入 app.core.security：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765" # 定义模块级常量 BASE，约束处理边界
DOC_ID = 1 # 定义模块级常量 DOC_ID，约束处理边界
VERSION_ID = 1 # 定义模块级常量 VERSION_ID，约束处理边界
OUT = ROOT / "data_sources" / "dod" / "case_adrp103_report.json"  # 设定 OUT：美国防部


def token() -> str:  # 定义 token：令牌
    c = sqlite3.connect(str(ROOT / "backend" / "data" / "kg_real.db")) # 调用 str：转换为字符串
    row = c.execute("SELECT id,username,role,max_clearance FROM users WHERE active=1 ORDER BY id LIMIT 1").fetchone()  # 设定 row：最高密级权限、角色
    c.close() # 调用 close：执行对应业务步骤
    return create_access_token(row[0], row[1], row[2], row[3]) # 调用 create_access_token：执行对应业务步骤


TOKEN = token()  # 设定 TOKEN：令牌


def call(method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:  # 定义 call：请求头、请求体
    hdr = {"Authorization": "Bearer " + TOKEN} # 设定 hdr：保存当前步骤处理结果
    if body is not None:  # 条件判定：请求体，命中后进入对应处理分支
        hdr["Content-Type"] = "application/json" # 传入或设定 对应字段：按业务契约赋值
    if headers:  # 条件判定：请求头，命中后进入对应处理分支
        hdr.update(headers)  # 执行调用：请求头
    req = urllib.request.Request(BASE + path, method=method,  # 设定 req：HTTP 请求封装
                                 data=json.dumps(body).encode() if body is not None else None,  # 设定 data：请求体
                                 headers=hdr)  # 设定 请求头：请求头
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(req, timeout=120) as resp:  # 上下文管理：HTTP 请求封装
            return json.load(resp) # 调用 load：执行对应业务步骤
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        raise RuntimeError(f"{method} {path} -> {e.code}: {e.read().decode()[:600]}")  # 抛出异常：编码，中止当前流程并向上层传播


def main() -> None: # 调用 main：执行对应业务步骤
    started = time.time() # 调用 time：执行对应业务步骤
    # 1) 画像确认
    profile = call("PUT", f"/api/v1/documents/{DOC_ID}/profile", {
        "docNo": "ADRP 1-03", "issuingOrg": "US Army", # 映射 docNo → ADRP 1-03", "issuingOrg": "US Army，用于筛选与中文展示
        "domainTags": ["movement and maneuver", "warfighting function"],  # 处理函数要素
        "businessTypes": [], "levelTags": ["doctrine"], # 映射 businessTypes → [], "levelTags": ["doctrine"]，用于筛选与中文展示
        "classification": 0, "confirm": True,  # 处理密级
    })
    print("1) profile confirmed:", profile.get("data", {}).get("profile_status"), flush=True) # 调用 get：按键读取字段值

    # 2) 创建抽取任务
    job = call("POST", "/api/v1/extraction/jobs",
               {"documentId": DOC_ID, "versionId": VERSION_ID},  # 处理文档标识、版本标识
               headers={"Idempotency-Key": "m33-adrp103-real-case-v1"})["data"]  # 设定 请求头：请求头
    jid = job["id"] # 设定 jid：保存当前步骤处理结果
    print("2) job created:", jid, job["status"], flush=True)  # 设定 状态：状态

    # 3) 轮询
    while True:
        st = call("GET", f"/api/v1/extraction/jobs/{jid}")["data"]  # 设定 st：要素抽取、后端接口客户端
        if st["status"] in ("completed", "failed", "done"):  # 条件判定：状态，命中后进入对应处理分支
            break  # 处理break
        time.sleep(2) # 调用 sleep：执行对应业务步骤
    print("3) job finished:", st["status"], st.get("progress_json"), "in %.1fs" % (time.time() - started), flush=True)  # 设定 状态：状态
    if st["status"] == "failed":  # 条件判定：状态，命中后进入对应处理分支
        raise RuntimeError("抽取任务失败")  # 抛出异常：RuntimeError("抽取任务失败")，中止当前流程并向上层传播

    # 4) 结果统计（直接读库，避免分页遗漏）
    c = sqlite3.connect(str(ROOT / "backend" / "data" / "kg_real.db"))
    total = c.execute("SELECT COUNT(*) FROM extraction_result WHERE job_id=?", (jid,)).fetchone()[0]  # 设定 总条数：抽取候选结果表
    conforms = c.execute("SELECT COUNT(*) FROM extraction_result WHERE job_id=? AND conforms=1", (jid,)).fetchone()[0]  # 设定 七要素合规校验：抽取候选结果表、七要素合规校验
    by_type = dict(c.execute( # 调用 execute：执行数据库语句
        "SELECT json_extract(payload_json,'$.elementType'),COUNT(*) FROM extraction_result WHERE job_id=? GROUP BY 1", (jid,)  # 设定 抽取候选结果表、本体要素类型：抽取候选结果表、本体要素类型
    ).fetchall()) # 调用 fetchall：执行对应业务步骤
    by_group = dict(c.execute( # 调用 execute：执行数据库语句
        "SELECT json_extract(payload_json,'$.dm2Group'),COUNT(*) FROM extraction_result WHERE job_id=? GROUP BY 1 ORDER BY 2 DESC", (jid,)  # 设定 抽取候选结果表：抽取候选结果表
    ).fetchall()) # 调用 fetchall：执行对应业务步骤
    review_pending = c.execute( # 调用 execute：执行数据库语句
        "SELECT COUNT(*) FROM review_queue WHERE target_type='extraction_result' AND status='pending'" # 传入或设定 对应字段：抽取候选结果表、状态
    ).fetchone()[0] # 调用 fetchone：执行对应业务步骤
    print("4) results:", total, "conforms:", conforms, "types:", by_type, "review pending:", review_pending, flush=True)  # 设定 七要素合规校验、复核：七要素合规校验、复核
    print("   groups:", by_group, flush=True) # 传入或设定 对应字段：按业务契约赋值

    # 5) 复核采纳：按六类要素与 DM2 数据组分层抽样真实高置信候选，全部走真实 decision API
    candidates = c.execute(
        "SELECT id,confidence,conforms,json_extract(payload_json,'$.elementType'),"  # 处理本体要素类型、置信度、七要素合规校验
        "json_extract(payload_json,'$.dm2Group'),json_extract(payload_json,'$.label') "  # 处理中文字段标签映射
        "FROM extraction_result WHERE job_id=? AND conforms=1 "  # 设定 抽取候选结果表：七要素合规校验
        "AND COALESCE(json_extract(payload_json,'$.needs_review'),0)=0 " # 调用 json_extract：执行对应业务步骤
        "ORDER BY confidence DESC", (jid,)  # 执行调用：置信度
    ).fetchall() # 调用 fetchall：执行对应业务步骤
    picked: list[tuple] = [] # 接口入参 picked，由调用方按契约传入
    seen_key: Counter = Counter() # 接口入参 seen_key，由调用方按契约传入
    for r in candidates:  # 遍历处理：r in candidates:，逐项执行下方逻辑
        key = (r[3], r[4]) # 设定 key：保存当前步骤处理结果
        if seen_key[key] < 12:  # 条件判定：seen_key[key] < 12:，命中后进入对应处理分支
            seen_key[key] += 1 # 传入 seen_key[key] + 参数
            picked.append(r) # 调用 append：追加条目到集合
        if len(picked) >= 120:  # 条件判定：len(picked) >= 120:，命中后进入对应处理分支
            break  # 处理break
    c.close() # 调用 close：执行对应业务步骤
    approved = 0 # 设定 approved：保存当前步骤处理结果
    failed = [] # 设定 failed：保存当前步骤处理结果
    for rid, conf, cf, et, grp, lbl in picked:  # 遍历处理：rid, conf, cf, et, grp, lbl in picked:，逐项执行下方逻辑
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            res = call("POST", f"/api/v1/review/extraction_result/{rid}/decision",  # 设定 res：抽取候选结果表、复核、后端接口客户端
                       {"decision": "approved", "note": "M33 真实案例分层采纳"}) # 按业务契约完成当前步骤处理
            if res.get("code") == 0:  # 条件判定：编码，命中后进入对应处理分支
                approved += 1 # 传入 approved + 参数
        except Exception as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            failed.append([rid, str(e)[:200]]) # 调用 str：转换为字符串
    print("5) approved:", approved, "of", len(picked), "failed:", len(failed), flush=True) # 调用 len：获取集合长度
    if failed:  # 条件判定：failed:，命中后进入对应处理分支
        print("   sample failures:", failed[:5], flush=True) # 传入或设定 对应字段：按业务契约赋值

    # 6) 系统功能反馈核验
    c = sqlite3.connect(str(ROOT / "backend" / "data" / "kg_real.db"))
    counts = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in [ # 调用 fetchone：执行对应业务步骤
        "instance", "evidence", "instance_evidence", "instance_node_link",  # 处理知识实例、证据锚点
        "instance_domain", "instance_view", "review_queue", "audit_log",  # 记录审计：审计日志表
    ]}
    instance_types = dict(c.execute( # 调用 execute：执行数据库语句
        "SELECT element_type,COUNT(*) FROM instance WHERE deleted_at IS NULL GROUP BY 1"  # 处理本体要素类型、软删除时间、知识实例
    ).fetchall()) # 调用 fetchall：执行对应业务步骤
    instance_groups = dict(c.execute( # 调用 execute：执行数据库语句
        "SELECT d.domain_group,COUNT(*) FROM instance_domain d JOIN instance i ON i.id=d.instance_id "  # 设定 知识实例：知识实例
        "WHERE i.deleted_at IS NULL GROUP BY 1 ORDER BY 2 DESC"  # 处理软删除时间
    ).fetchall()) # 调用 fetchall：执行对应业务步骤
    c.close() # 调用 close：执行对应业务步骤
    api_checks = {} # 设定 api_checks：保存当前步骤处理结果
    for name, path in [  # 遍历处理：名称，逐项执行下方逻辑
        ("graph", "/api/v1/graph?maxNodes=800&showWeak=false"),  # 设定 图谱、后端接口客户端：图谱、后端接口客户端
        ("metrics", "/api/v1/ops/metrics"),  # 处理运行指标、后端接口客户端
        ("documents", "/api/v1/documents"),  # 处理后端接口客户端
        ("standardTermStats", "/api/v1/standard-terminology/stats"),  # 处理标准、后端接口客户端
        ("standardTermRelations", "/api/v1/standard-terminology/relations"),  # 处理标准、后端接口客户端
        ("reviewQueue", "/api/v1/review/queue?limit=5"),  # 设定 复核、分页上限：复核、分页上限
        ("acceptance", "/api/v1/acceptance/report"),  # 处理上线验收、后端接口客户端
        ("views", "/api/v1/views"),  # 处理后端接口客户端
        ("instances", "/api/v1/instances?limit=5"),  # 设定 分页上限、后端接口客户端：分页上限、后端接口客户端
    ]:
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            r = call("GET", path) # 调用 call：执行对应业务步骤
            d = r.get("data") # 调用 get：按键读取字段值
            if isinstance(d, list):  # 条件判定：isinstance(d, list):，命中后进入对应处理分支
                api_checks[name] = {"ok": True, "count": len(d)}  # 设定 名称：名称
            elif isinstance(d, dict):  # 条件判定：f isinstance(d, dict):，命中后进入对应处理分支
                api_checks[name] = {"ok": True, "keys": list(d.keys())[:8],  # 设定 名称：名称
                                    "nodes": len(d.get("nodes", [])), "edges": len(d.get("edges", []))} # 映射 nodes → len(d.get("nodes", [])), "edges": len(d.get("edges", []))，用于筛选与中文展示
            else:  # 兜底分支：上述条件均未命中时执行
                api_checks[name] = {"ok": True}  # 设定 名称：名称
        except Exception as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            api_checks[name] = {"ok": False, "error": str(e)[:200]}  # 设定 名称：名称

    report = { # 设定 report：保存当前步骤处理结果
        "documentId": DOC_ID, "versionId": VERSION_ID, "jobId": jid,  # 处理文档标识、版本标识、任务标识
        "elapsedSec": round(time.time() - started, 1), # 映射 elapsedSec → round(time.time() - started, 1)，用于筛选与中文展示
        "extraction": {"total": total, "conforms": conforms, "byElementType": by_type,  # 处理要素抽取、七要素合规校验、总条数
                       "byDm2Group": by_group, "reviewPending": review_pending}, # 映射 byDm2Group → by_group, "reviewPending": review_pending}，用于筛选与中文展示
        "promotion": {"picked": len(picked), "approved": approved, "failed": failed[:10]}, # 映射 promotion → {"picked": len(picked), "approved": approved, "failed": failed[:10]}，用于筛选与中文展示
        "dbCounts": counts, "instanceTypes": instance_types, "instanceGroups": instance_groups, # 映射 dbCounts → counts, "instanceTypes": instance_types, "instanceGroups": instance_groups，用于筛选与中文展示
        "apiChecks": api_checks, # 映射 apiChecks → api_checks，用于筛选与中文展示
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8") # 调用 dumps：将对象序列化为 JSON
    print("6) report:", json.dumps(report, ensure_ascii=False, indent=2), flush=True) # 调用 dumps：将对象序列化为 JSON


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

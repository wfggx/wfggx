"""ATP 3-21.21 段3-5：画像确认 → 术语对齐 → 通用抽取 → 术语定向抽取（走真实 API）。"""
import json  # 引入 json：提供本模块所需的基础能力
import time  # 引入 time：提供本模块所需的基础能力
import urllib.request  # 引入 urllib.request：HTTP 请求封装
import urllib.error  # 引入 urllib.error：提供本模块所需的基础能力

BASE = "http://127.0.0.1:8765/api/v1"  # 设定 BASE：后端接口客户端
DOC_ID = 3 # 定义模块级常量 DOC_ID，约束处理边界
VER_ID = 3 # 定义模块级常量 VER_ID，约束处理边界


def unwrap(j): # 调用 unwrap：执行对应业务步骤
    if isinstance(j, dict) and "code" in j and "data" in j:  # 条件判定：编码，命中后进入对应处理分支
        return j["data"] # 返回当前计算或渲染结果
    return j # 返回当前计算或渲染结果


def req(method, path, body=None, token=None, headers=None):  # 定义 req：请求头、令牌、请求体
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None  # 设定 data：请求体
    h = {"Content-Type": "application/json"} # 设定 h：保存当前步骤处理结果
    if token:  # 条件判定：令牌，命中后进入对应处理分支
        h["Authorization"] = f"Bearer {token}" # 传入或设定 对应字段：令牌
    if headers:  # 条件判定：请求头，命中后进入对应处理分支
        h.update(headers)  # 执行调用：请求头
    r = urllib.request.Request(BASE + path, data=data, headers=h, method=method)  # 设定 r：请求头、HTTP 请求封装
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(r, timeout=300) as resp:  # 上下文管理：HTTP 请求封装
            return resp.status, unwrap(json.loads(resp.read().decode()))  # 返回状态，作为本步骤输出
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return e.code, e.read().decode()[:600]  # 返回编码，作为本步骤输出


def main(): # 调用 main：执行对应业务步骤
    code, res = req("POST", "/auth/login", {"username": "admin", "password": "Admin@12345"})  # 设定 编码：编码
    token = res["access_token"]  # 设定 令牌：令牌
    print("LOGIN ok") # 按业务契约完成当前步骤处理

    # 段3 画像确认
    profile = {
        "docNo": "ATP 3-21.21", "revisionNo": None, # 映射 docNo → ATP 3-21.21", "revisionNo": None，用于筛选与中文展示
        "issuingOrg": "美国陆军部", "effectiveFrom": "2016-03-22", "effectiveTo": None, # 映射 issuingOrg → 美国陆军部", "effectiveFrom": "2016-03-22", "effectiveTo": None，用于筛选与中文展示
        "domainTags": ["机动", "步兵营", "SBCT"], "businessTypes": ["作战条令"], # 映射 domainTags → ["机动", "步兵营", "SBCT"], "businessTypes": ["作战条令"]，用于筛选与中文展示
        "levelTags": ["战术"], "classification": 0, "confirm": True,  # 处理密级
    }
    code, res = req("PUT", f"/documents/{DOC_ID}/profile", profile, token)  # 设定 编码：令牌
    print("PROFILE", code, json.dumps(res, ensure_ascii=False)[:300])  # 设定 编码：编码

    # 段4 术语对齐
    code, res = req("POST", f"/documents/{DOC_ID}/term-alignment/analyze", {}, token,
                    {"Idempotency-Key": "atp-32121-align-v1"})  # 处理ATP 条令
    print("ALIGN", code, json.dumps(res, ensure_ascii=False)[:400])  # 设定 编码：编码
    code, al = req("GET", f"/documents/{DOC_ID}/term-alignment?page=1&limit=5", token=token)  # 设定 编码：术语对齐、令牌、分页上限
    print("ALIGN LIST", code, json.dumps(al, ensure_ascii=False)[:500])  # 设定 编码：编码

    # 段5 通用要素抽取（异步）
    code, res = req("POST", "/extraction/jobs",
                    {"documentId": DOC_ID, "versionId": VER_ID}, token,  # 处理文档标识、版本标识、令牌
                    {"Idempotency-Key": "atp-32121-extract-v1"})  # 处理ATP 条令
    print("EXTRACT JOB", code, json.dumps(res, ensure_ascii=False)[:300])  # 设定 编码：编码
    jid = res.get("jobId") or res.get("job_id") if isinstance(res, dict) else None  # 设定 jid：任务标识
    if jid:  # 条件判定：jid:，命中后进入对应处理分支
        for _ in range(60):  # 遍历处理：_ in range(60):，逐项执行下方逻辑
            _, j = req("GET", f"/extraction/jobs/{jid}", token=token)  # 设定 _, j：要素抽取、令牌
            st = j.get("status") if isinstance(j, dict) else None  # 设定 st：状态
            if st in ("done", "failed"):  # 条件判定：st in ("done", "failed"):，命中后进入对应处理分支
                break  # 处理break
            time.sleep(2) # 调用 sleep：执行对应业务步骤
        print("EXTRACT STATUS", st, json.dumps(j.get("progress"), ensure_ascii=False)[:300] if isinstance(j, dict) else "") # 调用 isinstance：校验对象类型
        _, rr = req("GET", f"/extraction/jobs/{jid}/results", token=token)  # 设定 _, rr：要素抽取、令牌
        print("EXTRACT RESULTS total", rr.get("total") if isinstance(rr, dict) else rr)  # 执行调用：总条数

    # 段5 术语定向抽取：取术语库中文主名
    _, terms_res = req("GET", "/terms?limit=30", token=token)
    terms = terms_res.get("items", []) if isinstance(terms_res, dict) else []  # 设定 terms：数据条目
    surfaces = [t.get("canonical") for t in terms if t.get("canonical")][:20] # 调用 get：按键读取字段值
    print("TERMS picked", len(surfaces), surfaces[:5]) # 调用 len：获取集合长度
    code, res = req("POST", "/term-extraction/jobs",  # 设定 编码：要素抽取、运行术语库
                    {"documentId": DOC_ID, "versionId": VER_ID, "terms": surfaces}, token,  # 处理文档标识、版本标识、令牌
                    {"Idempotency-Key": "atp-32121-term-extract-v1"})  # 处理运行术语库、ATP 条令
    print("TERM EXTRACT", code, json.dumps(res, ensure_ascii=False)[:400])  # 设定 编码：编码
    tid = res.get("jobId") or res.get("job_id") if isinstance(res, dict) else None  # 设定 tid：任务标识
    items = []  # 设定 数据条目：数据条目
    if tid:  # 条件判定：tid:，命中后进入对应处理分支
        _, tr = req("GET", f"/term-extraction/jobs/{tid}/results", token=token)  # 设定 _, tr：要素抽取、令牌、运行术语库
        items = tr.get("items", []) if isinstance(tr, dict) else []  # 接收数据条目入参，供本步骤按该维度处理
        print("TERM RESULTS", len(items), [ (i.get('term'), i.get('label'), i.get('pageNo')) for i in items[:5] ])  # 执行调用：数据条目、中文字段标签映射、运行术语库

    with open("data/atp_enrich_result.json", "w", encoding="utf-8") as f:  # 上下文管理：自动获取并释放资源
        json.dump({"docId": DOC_ID, "align": al if isinstance(al, dict) else str(al), # 调用 str：转换为字符串
                   "termSurfaces": surfaces, # 映射 termSurfaces → surfaces，用于筛选与中文展示
                   "termSample": items[:8] if isinstance(items, list) else []},  # 处理数据条目
                  f, ensure_ascii=False, indent=2) # 传入 f, ensure_ascii 参数


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

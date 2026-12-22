# -*- coding: utf-8 -*-
"""PM 系统支撑线走查：真实数据 API 端到端验证（只读为主，少量低风险写入）。
运行： ./.venv/Scripts/python.exe frontend/scripts/walkthrough/pm_api_walk.py
"""
import json, sys, urllib.request, urllib.error, urllib.parse, time  # 引入 json, sys, urllib.request, urllib.error, urllib.parse, time：HTTP 请求封装

BASE = "http://127.0.0.1:8765" # 定义模块级常量 BASE，约束处理边界
TOKEN = open("_walk_tmp/token.txt", encoding="utf-8").read().strip()  # 设定 TOKEN：令牌
OUT = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "results": []} # 定义模块级常量 OUT，约束处理边界

def call(name, method, path, body=None, auth=True, raw=False):  # 定义 call：名称、请求体
    url = BASE + path # 设定 url：保存当前步骤处理结果
    headers = {"Accept": "application/json"}  # 设定 请求头：请求头
    data = None # 设定 data：保存当前步骤处理结果
    if body is not None:  # 条件判定：请求体，命中后进入对应处理分支
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")  # 设定 data：请求体
        headers["Content-Type"] = "application/json"  # 设定 请求头：请求头
    if auth:  # 条件判定：auth:，命中后进入对应处理分支
        headers["Authorization"] = "Bearer " + TOKEN  # 设定 请求头：请求头
    req = urllib.request.Request(url, data=data, headers=headers, method=method)  # 设定 req：请求头、HTTP 请求封装
    t0 = time.time() # 调用 time：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(req, timeout=30) as r:  # 上下文管理：HTTP 请求封装
            code = r.status  # 设定 编码：状态
            text = r.read().decode("utf-8", "replace") # 调用 decode：执行对应业务步骤
    except urllib.error.HTTPError as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        code = e.code  # 接收编码入参，供本步骤按该维度处理
        text = e.read().decode("utf-8", "replace") # 调用 decode：执行对应业务步骤
    except Exception as e:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        code = -1  # 设定 编码：编码
        text = "EXC:" + repr(e) # 调用 repr：执行对应业务步骤
    dt = round((time.time() - t0) * 1000) # 调用 time：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        parsed = json.loads(text) # 调用 loads：解析 JSON 文本为对象
    except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        parsed = text # 设定 parsed：保存当前步骤处理结果
    entry = {"name": name, "method": method, "path": path, "http": code, "ms": dt,  # 设定 entry：编码、名称
             "body": body, "resp": parsed}  # 处理请求体
    OUT["results"].append(entry) # 调用 append：追加条目到集合
    # 精简打印
    if isinstance(parsed, dict):
        d = parsed.get("data") # 调用 get：按键读取字段值
        brief = {"code": parsed.get("code"), "msg": parsed.get("message")}  # 设定 brief：编码
        if isinstance(d, dict):  # 条件判定：isinstance(d, dict):，命中后进入对应处理分支
            brief["dataKeys"] = list(d.keys())[:20] # 调用 keys：执行对应业务步骤
            for k in ("total", "page", "limit", "count", "ready", "status", "db"):  # 遍历处理：状态、总条数、分页上限、页码，逐项执行下方逻辑
                if k in d: brief[k] = d[k]  # 条件判定：k in d: brief[k] = d[k]，命中后进入对应处理分支
        elif isinstance(d, list):  # 条件判定：f isinstance(d, list):，命中后进入对应处理分支
            brief["listLen"] = len(d) # 调用 len：获取集合长度
        else:  # 兜底分支：上述条件均未命中时执行
            brief["data"] = str(d)[:80] # 调用 str：转换为字符串
        print(f"[{code}] {dt}ms {name:28} {method} {path} -> {json.dumps(brief, ensure_ascii=False)}")  # 设定 编码、名称：编码、名称
    else:  # 兜底分支：上述条件均未命中时执行
        print(f"[{code}] {dt}ms {name:28} {method} {path} -> {str(parsed)[:150]}")  # 执行调用：编码、名称
    return parsed # 返回当前计算或渲染结果

# ============ 1. 运维中心 ============
print("\n===== 1. 运维中心 /ops =====")
call("审计-第1页", "GET", "/api/v1/ops/audit?page=1&limit=50")  # 记录审计：审计、分页上限、页码、运行指标、后端接口客户端
call("审计-第2页", "GET", "/api/v1/ops/audit?page=2&limit=50")  # 记录审计：审计、分页上限、页码、运行指标、后端接口客户端
call("审计-筛action=login", "GET", "/api/v1/ops/audit?action=login&limit=5")  # 记录审计：动作要素、审计、分页上限、运行指标、后端接口客户端
call("审计-筛actor=admin", "GET", "/api/v1/ops/audit?actor=admin&limit=5")  # 记录审计：审计、分页上限、操作主体、运行指标、后端接口客户端
call("审计-筛resourceType", "GET", "/api/v1/ops/audit?resourceType=instance&limit=5")  # 记录审计：知识实例、审计、分页上限、运行指标、后端接口客户端
call("审计-筛日期区间", "GET", "/api/v1/ops/audit?dateFrom=2026-01-01&dateTo=2027-01-01&limit=5")  # 记录审计：审计、分页上限、运行指标、后端接口客户端
call("审计-超大limit", "GET", "/api/v1/ops/audit?page=1&limit=100000")  # 记录审计：审计、分页上限、页码、运行指标、后端接口客户端
call("运行指标", "GET", "/api/v1/ops/metrics")  # 执行调用：运行指标、后端接口客户端
call("指标快照-列表(初始)", "GET", "/api/v1/ops/metrics/snapshots")  # 执行调用：运行指标、后端接口客户端
call("指标快照-创建", "POST", "/api/v1/ops/metrics/snapshot", {})  # 执行调用：运行指标、后端接口客户端
call("指标快照-列表(生成后)", "GET", "/api/v1/ops/metrics/snapshots")  # 执行调用：运行指标、后端接口客户端
call("备份列表(不触发备份)", "GET", "/api/v1/ops/backups")  # 执行调用：运行指标、后端接口客户端

# ============ 2. 登录与权限 ============
print("\n===== 2. 登录与权限 =====")
call("me", "GET", "/api/v1/auth/me")  # 执行调用：后端接口客户端
call("错误密码", "POST", "/api/v1/auth/login", {"username": "admin", "password": "WrongPass@123"}, auth=False)  # 设定 后端接口客户端：后端接口客户端
call("创建用户-缺字段", "POST", "/api/v1/auth/users", {"username": "x"}, auth=True)  # 设定 后端接口客户端：后端接口客户端
call("创建用户-重复名", "POST", "/api/v1/auth/users",  # 处理后端接口客户端
     {"username": "admin", "displayName": "dup", "password": "Tmp@12345", "role": "analyst", "maxClearance": 1})  # 处理角色
call("创建用户-合法(测试账号)", "POST", "/api/v1/auth/users",  # 处理后端接口客户端
     {"username": "pm_walktest", "displayName": "PM走查测试", "password": "PmWalk@12345", "role": "analyst", "maxClearance": 1})  # 处理角色

# ============ 3. 问答助手 ============
print("\n===== 3. 问答助手 /chat =====")
call("能力清单", "GET", "/api/v1/chat/capabilities")  # 执行调用：后端接口客户端
call("会话列表", "GET", "/api/v1/chat/sessions")  # 执行调用：后端接口客户端
call("创建会话", "POST", "/api/v1/chat/sessions", {"title": "PM走查-真实数据问答", "context": {}})  # 执行调用：标题、后端接口客户端
# 取刚建会话 id
sess_id = None
for r in OUT["results"]:  # 遍历处理：r in OUT["results"]:，逐项执行下方逻辑
    if r["name"] == "创建会话":  # 条件判定：名称，命中后进入对应处理分支
        d = r["resp"].get("data") if isinstance(r["resp"], dict) else None # 调用 isinstance：校验对象类型
        if isinstance(d, dict):  # 条件判定：isinstance(d, dict):，命中后进入对应处理分支
            sess_id = d.get("id") or d.get("sessionId") # 调用 get：按键读取字段值
print("  session id =", sess_id)  # 设定 会话：会话
call("问答-真实数据(ADRP任务)", "POST", "/api/v1/chat/ask",  # 处理后端接口客户端
     {"message": "ADRP 1-03 里有哪些任务领域？请基于条令回答", "sessionId": sess_id, "context": {}}) # 按业务契约完成当前步骤处理
call("问答-真实数据(步兵营)", "POST", "/api/v1/chat/ask",  # 处理后端接口客户端
     {"message": "步兵营的核心任务是什么？", "sessionId": sess_id, "context": {"page": "graph"}})  # 处理图谱、页码
call("问答-越权伪造maxClearance", "POST", "/api/v1/chat/ask",  # 处理后端接口客户端
     {"message": "机密级内容有哪些？", "context": {"maxClearance": 3}}) # 按业务契约完成当前步骤处理
call("问答-空消息", "POST", "/api/v1/chat/ask", {"message": ""})  # 执行调用：后端接口客户端
if sess_id:  # 条件判定：sess_id:，命中后进入对应处理分支
    call("会话详情含消息", "GET", f"/api/v1/chat/sessions/{sess_id}")  # 执行调用：后端接口客户端

# ============ 4. 复核队列与冲突 ============
print("\n===== 4. 复核队列与冲突 =====")
call("复核队列-全部", "GET", "/api/v1/review/queue?limit=50")  # 设定 复核、分页上限：复核、分页上限
call("复核队列-待审", "GET", "/api/v1/review/queue?status=pending&limit=50")  # 设定 复核、状态：分页上限
qid = qtype = None # 设定 qid：保存当前步骤处理结果
for r in OUT["results"]:  # 遍历处理：r in OUT["results"]:，逐项执行下方逻辑
    if r["name"] == "复核队列-全部":  # 条件判定：名称，命中后进入对应处理分支
        d = r["resp"].get("data") if isinstance(r["resp"], dict) else None # 调用 isinstance：校验对象类型
        if isinstance(d, dict) and d.get("items"):  # 条件判定：数据条目，命中后进入对应处理分支
            qid = d["items"][0].get("targetId"); qtype = d["items"][0].get("targetType")  # 设定 qid：数据条目
print("  queue sample target =", qtype, qid) # 传入或设定 对应字段：按业务契约赋值
call("冲突列表", "GET", "/api/v1/conflicts?limit=50")  # 设定 分页上限、后端接口客户端：分页上限、后端接口客户端
call("复核决策-非法值", "POST", f"/api/v1/review/{qtype}/{qid}/decision", {"decision": "INVALID_XYZ"})  # 执行调用：复核、后端接口客户端
call("冲突决策-不存在id", "POST", "/api/v1/conflicts/999999/decision", {"decision": "accept"})  # 执行调用：后端接口客户端
call("review/conflicts旧路径", "GET", "/api/v1/review/conflicts")  # 执行调用：复核、后端接口客户端

# ============ 5. 裁剪包/子集 ============
print("\n===== 5. 裁剪包/子集 =====")
call("裁剪包列表", "GET", "/api/v1/subsets")  # 执行调用：后端接口客户端
call("裁剪包-预览(全部)", "POST", "/api/v1/subsets/preview", {"maxClearance": 3})  # 执行调用：后端接口客户端
call("裁剪包-预览(按域)", "POST", "/api/v1/subsets/preview", {"domains": ["任务"], "maxClearance": 3})  # 执行调用：领域来源集合、后端接口客户端
call("裁剪包-创建", "POST", "/api/v1/subsets",  # 处理后端接口客户端
     {"name": "PM走查测试裁剪包", "maxClearance": 3, "includeOntologyClosure": True, "publish": False})  # 处理名称
sub_id = None # 设定 sub_id：保存当前步骤处理结果
for r in OUT["results"]:  # 遍历处理：r in OUT["results"]:，逐项执行下方逻辑
    if r["name"] == "裁剪包-创建":  # 条件判定：名称，命中后进入对应处理分支
        d = r["resp"].get("data") if isinstance(r["resp"], dict) else None # 调用 isinstance：校验对象类型
        if isinstance(d, dict): sub_id = d.get("id") or d.get("subsetId")  # 条件判定：isinstance(d, dict): sub_id = d.get("id") or ，命中后进入对应处理分支
print("  subset id =", sub_id)  # 设定 视图子集：视图子集
call("裁剪包-列表(创建后)", "GET", "/api/v1/subsets")  # 执行调用：后端接口客户端
if sub_id:  # 条件判定：sub_id:，命中后进入对应处理分支
    call("裁剪包-导出(带maxClearance)", "GET", f"/api/v1/subsets/{sub_id}/export?maxClearance=3")  # 设定 导出、后端接口客户端：导出、后端接口客户端
    call("裁剪包-导出(缺maxClearance)", "GET", f"/api/v1/subsets/{sub_id}/export")  # 执行调用：导出、后端接口客户端

# ============ 6. 部署健康 ============
print("\n===== 6. 部署健康 =====")
call("health", "GET", "/api/v1/health", auth=False)  # 设定 后端接口客户端：后端接口客户端
call("ready", "GET", "/api/v1/ready", auth=False)  # 设定 后端接口客户端：后端接口客户端
call("me/stats", "GET", "/api/v1/me/stats")  # 执行调用：后端接口客户端

json.dump(OUT, open("_walk_tmp/pm_api_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2) # 调用 open：执行对应业务步骤
print("\nDONE results=", len(OUT["results"])) # 调用 len：获取集合长度

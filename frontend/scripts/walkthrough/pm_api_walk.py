# -*- coding: utf-8 -*-
"""PM 系统支撑线走查：真实数据 API 端到端验证（只读为主，少量低风险写入）。
运行： ./.venv/Scripts/python.exe frontend/scripts/walkthrough/pm_api_walk.py
"""
import json, sys, urllib.request, urllib.error, urllib.parse, time

BASE = "http://127.0.0.1:8765"
TOKEN = open("_walk_tmp/token.txt", encoding="utf-8").read().strip()
OUT = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "results": []}

def call(name, method, path, body=None, auth=True, raw=False):
    url = BASE + path
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if auth:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            code = r.status
            text = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        code = e.code
        text = e.read().decode("utf-8", "replace")
    except Exception as e:
        code = -1
        text = "EXC:" + repr(e)
    dt = round((time.time() - t0) * 1000)
    try:
        parsed = json.loads(text)
    except Exception:
        parsed = text
    entry = {"name": name, "method": method, "path": path, "http": code, "ms": dt,
             "body": body, "resp": parsed}
    OUT["results"].append(entry)
    # 精简打印
    if isinstance(parsed, dict):
        d = parsed.get("data")
        brief = {"code": parsed.get("code"), "msg": parsed.get("message")}
        if isinstance(d, dict):
            brief["dataKeys"] = list(d.keys())[:20]
            for k in ("total", "page", "limit", "count", "ready", "status", "db"):
                if k in d: brief[k] = d[k]
        elif isinstance(d, list):
            brief["listLen"] = len(d)
        else:
            brief["data"] = str(d)[:80]
        print(f"[{code}] {dt}ms {name:28} {method} {path} -> {json.dumps(brief, ensure_ascii=False)}")
    else:
        print(f"[{code}] {dt}ms {name:28} {method} {path} -> {str(parsed)[:150]}")
    return parsed

# ============ 1. 运维中心 ============
print("\n===== 1. 运维中心 /ops =====")
call("审计-第1页", "GET", "/api/v1/ops/audit?page=1&limit=50")
call("审计-第2页", "GET", "/api/v1/ops/audit?page=2&limit=50")
call("审计-筛action=login", "GET", "/api/v1/ops/audit?action=login&limit=5")
call("审计-筛actor=admin", "GET", "/api/v1/ops/audit?actor=admin&limit=5")
call("审计-筛resourceType", "GET", "/api/v1/ops/audit?resourceType=instance&limit=5")
call("审计-筛日期区间", "GET", "/api/v1/ops/audit?dateFrom=2026-01-01&dateTo=2027-01-01&limit=5")
call("审计-超大limit", "GET", "/api/v1/ops/audit?page=1&limit=100000")
call("运行指标", "GET", "/api/v1/ops/metrics")
call("指标快照-列表(初始)", "GET", "/api/v1/ops/metrics/snapshots")
call("指标快照-创建", "POST", "/api/v1/ops/metrics/snapshot", {})
call("指标快照-列表(生成后)", "GET", "/api/v1/ops/metrics/snapshots")
call("备份列表(不触发备份)", "GET", "/api/v1/ops/backups")

# ============ 2. 登录与权限 ============
print("\n===== 2. 登录与权限 =====")
call("me", "GET", "/api/v1/auth/me")
call("错误密码", "POST", "/api/v1/auth/login", {"username": "admin", "password": "WrongPass@123"}, auth=False)
call("创建用户-缺字段", "POST", "/api/v1/auth/users", {"username": "x"}, auth=True)
call("创建用户-重复名", "POST", "/api/v1/auth/users",
     {"username": "admin", "displayName": "dup", "password": "Tmp@12345", "role": "analyst", "maxClearance": 1})
call("创建用户-合法(测试账号)", "POST", "/api/v1/auth/users",
     {"username": "pm_walktest", "displayName": "PM走查测试", "password": "PmWalk@12345", "role": "analyst", "maxClearance": 1})

# ============ 3. 问答助手 ============
print("\n===== 3. 问答助手 /chat =====")
call("能力清单", "GET", "/api/v1/chat/capabilities")
call("会话列表", "GET", "/api/v1/chat/sessions")
call("创建会话", "POST", "/api/v1/chat/sessions", {"title": "PM走查-真实数据问答", "context": {}})
# 取刚建会话 id
sess_id = None
for r in OUT["results"]:
    if r["name"] == "创建会话":
        d = r["resp"].get("data") if isinstance(r["resp"], dict) else None
        if isinstance(d, dict):
            sess_id = d.get("id") or d.get("sessionId")
print("  session id =", sess_id)
call("问答-真实数据(ADRP任务)", "POST", "/api/v1/chat/ask",
     {"message": "ADRP 1-03 里有哪些任务领域？请基于条令回答", "sessionId": sess_id, "context": {}})
call("问答-真实数据(步兵营)", "POST", "/api/v1/chat/ask",
     {"message": "步兵营的核心任务是什么？", "sessionId": sess_id, "context": {"page": "graph"}})
call("问答-越权伪造maxClearance", "POST", "/api/v1/chat/ask",
     {"message": "机密级内容有哪些？", "context": {"maxClearance": 3}})
call("问答-空消息", "POST", "/api/v1/chat/ask", {"message": ""})
if sess_id:
    call("会话详情含消息", "GET", f"/api/v1/chat/sessions/{sess_id}")

# ============ 4. 复核队列与冲突 ============
print("\n===== 4. 复核队列与冲突 =====")
call("复核队列-全部", "GET", "/api/v1/review/queue?limit=50")
call("复核队列-待审", "GET", "/api/v1/review/queue?status=pending&limit=50")
qid = qtype = None
for r in OUT["results"]:
    if r["name"] == "复核队列-全部":
        d = r["resp"].get("data") if isinstance(r["resp"], dict) else None
        if isinstance(d, dict) and d.get("items"):
            qid = d["items"][0].get("targetId"); qtype = d["items"][0].get("targetType")
print("  queue sample target =", qtype, qid)
call("冲突列表", "GET", "/api/v1/conflicts?limit=50")
call("复核决策-非法值", "POST", f"/api/v1/review/{qtype}/{qid}/decision", {"decision": "INVALID_XYZ"})
call("冲突决策-不存在id", "POST", "/api/v1/conflicts/999999/decision", {"decision": "accept"})
call("review/conflicts旧路径", "GET", "/api/v1/review/conflicts")

# ============ 5. 裁剪包/子集 ============
print("\n===== 5. 裁剪包/子集 =====")
call("裁剪包列表", "GET", "/api/v1/subsets")
call("裁剪包-预览(全部)", "POST", "/api/v1/subsets/preview", {"maxClearance": 3})
call("裁剪包-预览(按域)", "POST", "/api/v1/subsets/preview", {"domains": ["任务"], "maxClearance": 3})
call("裁剪包-创建", "POST", "/api/v1/subsets",
     {"name": "PM走查测试裁剪包", "maxClearance": 3, "includeOntologyClosure": True, "publish": False})
sub_id = None
for r in OUT["results"]:
    if r["name"] == "裁剪包-创建":
        d = r["resp"].get("data") if isinstance(r["resp"], dict) else None
        if isinstance(d, dict): sub_id = d.get("id") or d.get("subsetId")
print("  subset id =", sub_id)
call("裁剪包-列表(创建后)", "GET", "/api/v1/subsets")
if sub_id:
    call("裁剪包-导出(带maxClearance)", "GET", f"/api/v1/subsets/{sub_id}/export?maxClearance=3")
    call("裁剪包-导出(缺maxClearance)", "GET", f"/api/v1/subsets/{sub_id}/export")

# ============ 6. 部署健康 ============
print("\n===== 6. 部署健康 =====")
call("health", "GET", "/api/v1/health", auth=False)
call("ready", "GET", "/api/v1/ready", auth=False)
call("me/stats", "GET", "/api/v1/me/stats")

json.dump(OUT, open("_walk_tmp/pm_api_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\nDONE results=", len(OUT["results"]))

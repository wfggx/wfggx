# -*- coding: utf-8 -*-
"""问答助手探针：不同措辞/长度的查询 → 命中与错误。"""
import json, urllib.request, urllib.error  # 引入 json, urllib.request, urllib.error：HTTP 请求封装
BASE="http://127.0.0.1:8765"; TOKEN=open("_walk_tmp/token.txt",encoding="utf-8").read().strip()  # 设定 BASE：令牌
def ask(msg): # 调用 ask：执行对应业务步骤
    req=urllib.request.Request(BASE+"/api/v1/chat/ask",  # 设定 req：HTTP 请求封装、后端接口客户端
        data=json.dumps({"message":msg},ensure_ascii=False).encode(), # 调用 encode：执行对应业务步骤
        headers={"Content-Type":"application/json","Authorization":"Bearer "+TOKEN},method="POST")  # 设定 请求头：请求头
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        with urllib.request.urlopen(req,timeout=30) as r: code=r.status; txt=r.read().decode()  # 上下文管理：HTTP 请求封装、状态、编码
    except urllib.error.HTTPError as e: code=e.code; txt=e.read().decode()  # 捕获异常：编码，保证故障可解释
    except Exception as e: return ("EXC",repr(e))  # 捕获异常：执行降级或返回明确错误，保证故障可解释
    try: d=json.loads(txt)  # 进入异常保护块，捕获下游依赖或数据异常
    except: d=txt  # 捕获异常：执行降级或返回明确错误，保证故障可解释
    return (code,d)  # 返回编码，作为本步骤输出

msgs=[  # 设定 msgs：msgs=[
 "联合作战",              # 真实术语，恰好是意图词？
 "联合火力",  # 处理"联合火力",
 "联合作战区域", # 按业务契约完成当前步骤处理
 "实施战术部署",           # 真实实例标签
 "执行警戒和召回", # 按业务契约完成当前步骤处理
 "步兵营",  # 处理"步兵营",
 "战术单位动员", # 按业务契约完成当前步骤处理
 "有哪些术语？", # 按业务契约完成当前步骤处理
 "统计一下知识库规模", # 按业务契约完成当前步骤处理
 "请列出所有联合职能的实例", # 按业务契约完成当前步骤处理
 "什么是统一指挥？", # 按业务契约完成当前步骤处理
 "ADRP 1-03 中战术部署的定义是什么？", # 按业务契约完成当前步骤处理
 "第1.1条执行战术单位动员 的证据出处？", # 按业务契约完成当前步骤处理
]
for m in msgs:  # 遍历处理：m in msgs:，逐项执行下方逻辑
    code,d=ask(m)  # 设定 编码：编码
    if isinstance(d,dict) and d.get("code")==0:  # 条件判定：编码，命中后进入对应处理分支
        x=d["data"] # 设定 x：保存当前步骤处理结果
        print(f"[{code}] {m!r}\n   intent={x.get('intent')} ch={x.get('channel')} fid={x.get('fidelity')} cites={len(x.get('citations') or [])} facts={ (x.get('evidence') or {}).get('factCount')}")  # 设定 编码：证据锚点
        print("   content=",str(x.get('content'))[:180].replace('\n',' ')) # 调用 replace：执行对应业务步骤
    else:  # 兜底分支：上述条件均未命中时执行
        print(f"[{code}] {m!r} -> {json.dumps(d,ensure_ascii=False)[:200]}")  # 设定 编码：编码

# -*- coding: utf-8 -*-
"""问答助手探针：不同措辞/长度的查询 → 命中与错误。"""
import json, urllib.request, urllib.error
BASE="http://127.0.0.1:8765"; TOKEN=open("_walk_tmp/token.txt",encoding="utf-8").read().strip()
def ask(msg):
    req=urllib.request.Request(BASE+"/api/v1/chat/ask",
        data=json.dumps({"message":msg},ensure_ascii=False).encode(),
        headers={"Content-Type":"application/json","Authorization":"Bearer "+TOKEN},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=30) as r: code=r.status; txt=r.read().decode()
    except urllib.error.HTTPError as e: code=e.code; txt=e.read().decode()
    except Exception as e: return ("EXC",repr(e))
    try: d=json.loads(txt)
    except: d=txt
    return (code,d)

msgs=[
 "联合作战",              # 真实术语，恰好是意图词？
 "联合火力",
 "联合作战区域",
 "实施战术部署",           # 真实实例标签
 "执行警戒和召回",
 "步兵营",
 "战术单位动员",
 "有哪些术语？",
 "统计一下知识库规模",
 "请列出所有联合职能的实例",
 "什么是统一指挥？",
 "ADRP 1-03 中战术部署的定义是什么？",
 "第1.1条执行战术单位动员 的证据出处？",
]
for m in msgs:
    code,d=ask(m)
    if isinstance(d,dict) and d.get("code")==0:
        x=d["data"]
        print(f"[{code}] {m!r}\n   intent={x.get('intent')} ch={x.get('channel')} fid={x.get('fidelity')} cites={len(x.get('citations') or [])} facts={ (x.get('evidence') or {}).get('factCount')}")
        print("   content=",str(x.get('content'))[:180].replace('\n',' '))
    else:
        print(f"[{code}] {m!r} -> {json.dumps(d,ensure_ascii=False)[:200]}")

"""M8 灌数编排：把一份条令文本走完八段主链路（导入→解析→画像→对齐→抽取→闸门→复核→发布）。

用法（需先启动服务）：
    python scripts/ingest_doctrine.py --file scripts/sample_doctrine.txt \
        --title "联合作战条令样例" --classification 1 --base http://127.0.0.1:8765/api/v1

幂等：以 --key 为前缀生成各段 Idempotency-Key，重复执行同批次不产生重复数据。
发布：闸门通过候选自动入复核队列；本脚本对 approved 候选执行复核采纳 + 生命周期发布。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import argparse  # 引入 argparse：提供本模块所需的基础能力
import hashlib  # 引入 hashlib：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

try:  # 进入异常保护块，捕获下游依赖或数据异常
    import httpx  # 引入 httpx：提供本模块所需的基础能力
except ImportError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
    print("需要 httpx: python -m pip install httpx") # 按业务契约完成当前步骤处理
    raise SystemExit(1)  # 抛出异常：SystemExit(1)，中止当前流程并向上层传播


def main() -> int: # 调用 main：执行对应业务步骤
    ap = argparse.ArgumentParser() # 调用 ArgumentParser：执行对应业务步骤
    ap.add_argument("--file", required=True) # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--title", default="条令灌数样例")  # 设定 标题：标题
    ap.add_argument("--classification", type=int, default=1)  # 设定 密级：密级
    ap.add_argument("--base", default="http://127.0.0.1:8765/api/v1") # 传入或设定 对应字段：后端接口客户端
    ap.add_argument("--user", default="admin") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--password", default="Admin@12345") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--key", default=None, help="批次幂等键前缀；默认按文件哈希生成") # 调用 add_argument：执行对应业务步骤
    ap.add_argument("--auto-review", action="store_true", default=True,  # 设定 复核、动作要素：复核、动作要素
                    help="自动复核采纳闸门通过候选（默认开启）") # 设定 help：保存当前步骤处理结果
    args = ap.parse_args() # 调用 parse_args：执行对应业务步骤

    path = Path(args.file) # 调用 Path：执行对应业务步骤
    if not path.exists():  # 条件判定：not path.exists():，命中后进入对应处理分支
        print(f"文件不存在: {path}") # 按业务契约完成当前步骤处理
        return 1 # 返回当前计算或渲染结果
    content = path.read_bytes() # 调用 read_bytes：执行对应业务步骤
    key = args.key or "ingest-" + hashlib.sha256(content).hexdigest()[:12] # 调用 hexdigest：执行对应业务步骤

    c = httpx.Client(base_url=args.base, timeout=90) # 调用 Client：执行对应业务步骤
    r = c.post("/auth/login", json={"username": args.user, "password": args.password}) # 调用 post：执行对应业务步骤
    if r.status_code != 200:  # 条件判定：r.status_code != 200:，命中后进入对应处理分支
        print("登录失败", r.text[:200]); return 1 # 按业务契约完成当前步骤处理
    tok = r.json()["data"]["access_token"] # 调用 json：执行对应业务步骤
    h = {"Authorization": f"Bearer {tok}"} # 设定 h：保存当前步骤处理结果

    def step(name: str, label: str):  # 定义 step：中文字段标签映射、名称
        print(f"[{label}] {name}")  # 执行调用：中文字段标签映射、名称

    # 段1 导入
    step("文档导入", "1/8")
    r = c.post("/documents", # 调用 post：执行对应业务步骤
               data={"classification": str(args.classification), "title": args.title},  # 设定 data：密级、标题
               files={"file": (path.name, content, "text/plain")},  # 设定 files：名称
               headers={**h, "Idempotency-Key": f"{key}-import"})  # 设定 请求头：请求头
    if r.status_code != 200:  # 条件判定：r.status_code != 200:，命中后进入对应处理分支
        print("导入失败", r.text[:200]); return 1 # 按业务契约完成当前步骤处理
    d = r.json()["data"] # 调用 json：执行对应业务步骤
    did, vid = d["documentId"], d["versionId"]  # 设定 did, vid：文档标识、版本标识
    print(f"  document_id={did} version_id={vid} idempotent={d.get('idempotent')}")  # 设定 文档归属：版本归属

    # 段2 解析
    step("解析分段", "2/8")
    r = c.post(f"/documents/{did}/structure/parse", data={"version_id": str(vid)},  # 设定 r：版本归属
               headers={**h, "Idempotency-Key": f"{key}-parse"})  # 设定 请求头：请求头
    print("  ", r.status_code, r.json().get("message")) # 调用 get：按键读取字段值

    # 段3 画像确认（门禁）
    step("画像确认", "3/8")
    r = c.put(f"/documents/{did}/profile", json={ # 调用 put：执行对应业务步骤
        "classification": args.classification, "confirm": True,  # 处理密级
        "domainTags": ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"], # 映射 domainTags → ["陆域"], "businessTypes": ["作战"], "levelTags": ["战术"]，用于筛选与中文展示
    }, headers=h)  # 设定 请求头：请求头
    if r.status_code != 200:  # 条件判定：r.status_code != 200:，命中后进入对应处理分支
        print("画像确认失败", r.text[:200]); return 1 # 按业务契约完成当前步骤处理

    # 段4 术语对齐 + 裁决
    step("术语对齐", "4/8")
    r = c.post(f"/documents/{did}/term-alignment/analyze",  # 设定 r：术语对齐、运行术语库
               headers={**h, "Idempotency-Key": f"{key}-align"})  # 设定 请求头：请求头
    align = r.json().get("data", {}) # 调用 get：按键读取字段值
    print("  对齐候选:", align.get("total"), "分布:", align.get("distribution"))  # 执行调用：总条数
    r = c.get(f"/documents/{did}/term-alignment", headers=h)  # 设定 r：术语对齐、请求头、运行术语库
    cands = r.json().get("data", {}).get("items", [])  # 设定 cands：数据条目
    decided = 0 # 设定 decided：保存当前步骤处理结果
    for cand in cands:  # 遍历处理：cand in cands:，逐项执行下方逻辑
        if cand.get("decision") == "pending":  # 条件判定：cand.get("decision") == "pending":，命中后进入对应处理分支
            dr = c.post(f"/term-alignment/{cand['id']}/decision",  # 设定 dr：术语对齐、运行术语库
                        json={"decision": "approved", "note": "灌数自动裁决"}, headers=h)  # 设定 json：请求头
            decided += 1 if dr.status_code == 200 else 0 # 传入 decided + 参数
    print(f"  已裁决 {decided}/{len(cands)}") # 调用 len：获取集合长度

    # 段5+6 抽取 + 证据闸门
    step("要素抽取与闸门", "5-6/8")
    r = c.post("/extraction/jobs", json={"documentId": did, "versionId": vid},  # 设定 r：要素抽取、文档标识、版本标识
               headers={**h, "Idempotency-Key": f"{key}-extract"})  # 设定 请求头：请求头
    if r.status_code != 202:  # 条件判定：r.status_code != 202:，命中后进入对应处理分支
        print("抽取失败", r.text[:200]); return 1 # 按业务契约完成当前步骤处理
    jid = r.json()["data"]["id"] # 调用 json：执行对应业务步骤
    r = c.get(f"/extraction/jobs/{jid}/results?conforms=1", headers=h)  # 设定 r：要素抽取、七要素合规校验、请求头
    results = r.json().get("data", {}).get("items", [])  # 设定 results：数据条目
    print(f"  闸门通过候选 {len(results)}") # 调用 len：获取集合长度

    # 段7 复核采纳
    step("人工复核(自动)", "7/8")
    approved = 0 # 设定 approved：保存当前步骤处理结果
    if args.auto_review:  # 条件判定：args.auto_review:，命中后进入对应处理分支
        r = c.get("/review/queue", headers=h)  # 设定 r：请求头、复核
        queue = r.json().get("data", {}).get("items", [])  # 设定 queue：数据条目
        targets = [q for q in queue # 设定 targets：保存当前步骤处理结果
                   if q.get("targetType") == "extraction_result"  # 条件判定：抽取候选结果表，命中后进入对应处理分支
                   and q.get("status") == "pending"]  # 设定 状态：状态
        for q in targets:  # 遍历处理：q in targets:，逐项执行下方逻辑
            dr = c.post(f"/review/extraction_result/{q['targetId']}/decision",  # 设定 dr：抽取候选结果表、复核
                        json={"decision": "approved", "note": "灌数自动复核"}, headers=h)  # 设定 json：请求头
            if dr.status_code == 200:  # 条件判定：dr.status_code == 200:，命中后进入对应处理分支
                approved += 1 # 传入 approved + 参数
    print(f"  复核采纳 {approved}") # 按业务契约完成当前步骤处理

    # 段7b 归属校正（四维归属属于 M4 人工工作台；灌数时按画像回填领域/任务，补齐四维）
    step("四维归属校正", "7b/8")
    r = c.get(f"/documents/{did}/profile", headers=h)  # 设定 r：请求头
    prof = r.json().get("data", {}) or {} # 调用 get：按键读取字段值
    domains = prof.get("domainTags") or []  # 设定 领域来源集合：领域来源集合
    tasks = prof.get("businessTypes") or [] # 调用 get：按键读取字段值
    curated = 0 # 设定 curated：保存当前步骤处理结果
    r = c.get(f"/instances?limit=200", headers=h)  # 设定 r：请求头、分页上限
    for inst in r.json().get("data", {}).get("items", []):  # 遍历处理：数据条目，逐项执行下方逻辑
        if inst.get("reviewStatus") != "approved":  # 条件判定：复核状态，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        iid = inst["id"] # 设定 iid：保存当前步骤处理结果
        patch = {} # 设定 patch：保存当前步骤处理结果
        # 节点维（有 ontologyNodeId 即补 nodeLinks）
        if inst.get("ontologyNodeId"):
            patch["nodeLinks"] = [inst["ontologyNodeId"]] # 传入或设定 对应字段：按业务契约赋值
        # 视图维：用实例已投影视图，缺省挂 AV-1
        vr = c.get(f"/instances/{iid}", headers=h)
        views = (vr.json().get("data", {}) or {}).get("views") or ["AV-1"] # 调用 get：按键读取字段值
        patch["views"] = views # 传入 patch["views"] 参数
        patch["domains"] = domains or ["未分类"]  # 接收领域来源集合入参，供本步骤按该维度处理
        patch["tasks"] = tasks or ["未分类"] # 传入 patch["tasks"] 参数
        pr = c.patch(f"/instances/{iid}", json=patch, headers=h)  # 设定 pr：请求头
        curated += 1 if pr.status_code == 200 else 0 # 传入 curated + 参数
    print(f"  归属校正 {curated}") # 按业务契约完成当前步骤处理

    # 段8 发布确认
    step("采纳发布", "8/8")
    r = c.get("/instances?reviewStatus=approved&limit=200", headers=h)  # 设定 r：复核状态、请求头、分页上限
    instances = r.json().get("data", {}).get("items", [])  # 设定 instances：数据条目
    published = 0 # 设定 published：保存当前步骤处理结果
    for inst in instances:  # 遍历处理：inst in instances:，逐项执行下方逻辑
        if inst.get("lifecycleState") != "approved":  # 条件判定：inst.get("lifecycleState") != "approved":，命中后进入对应处理分支
            pr = c.post("/lifecycle/publish", json={ # 调用 post：执行对应业务步骤
                "targetType": "instance", "targetId": inst["id"],  # 处理知识实例
            }, headers=h)  # 设定 请求头：请求头
            if pr.status_code == 200:  # 条件判定：pr.status_code == 200:，命中后进入对应处理分支
                published += 1 # 传入 published + 参数
    print(f"  发布实例 {published}") # 按业务契约完成当前步骤处理

    # 验收报告
    step("验收门禁", "Go/No-Go")
    r = c.get("/acceptance/report", headers=h)  # 设定 r：上线验收、请求头
    rep = r.json().get("data", {}) # 调用 get：按键读取字段值
    print(f"  {rep.get('goNoGo')}  {rep.get('passed')}/{rep.get('total')} 项通过")  # 执行调用：总条数
    for chk in rep.get("checks", []):  # 遍历处理：chk in rep.get("checks", []):，逐项执行下方逻辑
        print(f"    {'OK ' if chk['passed'] else 'NO '} {chk['name']}: {chk['detail'][:90]}")  # 执行调用：名称

    return 0 if rep.get("passed", 0) >= 5 else 2 # 调用 get：按键读取字段值


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    raise SystemExit(main())  # 抛出异常：SystemExit(main())，中止当前流程并向上层传播

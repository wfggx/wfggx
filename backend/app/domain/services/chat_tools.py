"""对话助手的确定性检索工具层（M19）。

设计原则：知识准确性全部来自已有 repo / SQL，模型只做语言组织。
每个工具返回统一结构 {type, title, items, citations, text}，其中：
- items：结构化事实（供模型引用、供前端渲染）
- citations：可跳转引用 {kind, id, label, path}
- text：无需模型时的确定性兜底描述
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text as sql  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.domain.services import chat_precision as cp  # 精准检索增强
from app.domain.services import doctrine_statement_service as dss  # M41：规定级条令知识条目检索
from app.infrastructure.repositories import graph_repo, instance_repo, term_repo, view_repo  # 引入 app.infrastructure.repositories：知识实例仓储

# 意图 → 中文名
INTENT_LABELS = {
    "term": "术语查询", "instance": "知识实例", "link": "链路关系",  # 处理知识实例、运行术语库
    "evidence": "证据溯源", "view": "视图模型", "recommend": "场景推荐",  # 处理证据锚点、视图
    "stats": "数据统计", "general": "知识问答", "document": "条令档案",  # 意图中文名
    "statement": "条令规定",  # M41：规定级知识条目
}

# 场景上下文：页面 → 相关工具
PAGE_HINTS = {
    "/documents": ["term", "instance"], "/alignment": ["term"],  # 处理术语对齐、知识实例、运行术语库
    "/terms": ["term"], "/task-ontology": ["link", "instance"],  # 处理知识实例、运行术语库、任务要素
    "/extraction": ["instance"], "/review": ["instance", "evidence"],  # 处理要素抽取、知识实例、证据锚点、复核
    "/instances": ["instance", "evidence"], "/views": ["view", "instance"],  # 处理知识实例、证据锚点、视图
    "/graph": ["link", "instance"], "/impact": ["link", "instance"],  # 处理知识实例、影响分析、图谱
    "/subsets": ["view", "instance"], "/": ["stats", "recommend"],  # 处理知识实例、视图
}


def detect_intent(message: str, context: dict | None = None) -> str: # 调用 detect_intent：执行对应业务步骤
    """规则优先的意图识别（确定性、零延迟、可测试）。"""
    m = (message or "").strip() # 调用 strip：执行对应业务步骤
    # M41：规定级条令知识优先——"装备执行什么任务、遵循什么规则、在什么环境下达成什么效果"
    if re.search(r"(遵循|遵守|执行什么任务|遂行什么任务|什么规则|什么原则|什么约束|"
                 r"什么环境|什么条件|达成什么效果|达到什么效果|实现什么效果|"
                 r"条令规定|规定.*如何|如何执行|应当如何|必须如何|需要遵循)", m):
        return "statement"  # 规定级条目检索
    # 指定条令或视图优先路由到对应精准工具，避免被全局统计抢先拦截
    if cp.find_doc_no(m) and re.search(r"(画像|文号|生效|发布|多少|统计|覆盖|实例|关系|有哪些|档案|内容)", m):  # 条令维度
        return "document"  # 条令档案工具
    if cp.find_view_code(m) and re.search(r"(数据|实例|关系|节点|投影|多少|内容|展示|有哪些)", m):  # 视图维度
        return "view"  # 视图真实投影工具
    if re.search(r"(多少|数量|统计|覆盖|有几个|总数|概览|规模|分布)", m):  # 条件判定：re.search(r"(多少|数量|统计|覆盖|有几个|总数|概览|规模|分布)", m，命中后进入对应处理分支
        return "stats" # 返回当前计算或渲染结果
    if re.search(r"(证据|出处|来源|依据|引用|哪段|原文|锚点|追溯)", m):  # 条件判定：re.search(r"(证据|出处|来源|依据|引用|哪段|原文|锚点|追溯)", m)，命中后进入对应处理分支
        return "evidence"  # 返回证据锚点，作为本步骤输出
    if re.search(r"(链路|关系|关联|上下游|怎么连|连接|路径|邻居|依赖|影响|拓扑)", m):  # 条件判定：re.search(r"(链路|关系|关联|上下游|怎么连|连接|路径|邻居|依赖|影响|，命中后进入对应处理分支
        return "link" # 返回当前计算或渲染结果
    if re.search(r"(视图|OV-|SV-|AV-|DIV-|DoDAF|矩阵|模型)", m, re.IGNORECASE):  # 条件判定：re.search(r"(视图|OV-|SV-|AV-|DIV-|DoDAF|矩阵|模型)，命中后进入对应处理分支
        return "view"  # 返回视图，作为本步骤输出
    if re.search(r"(推荐|相关|建议|还应该|接下来|延伸|场景|我应该关注)", m):  # 条件判定：re.search(r"(推荐|相关|建议|还应该|接下来|延伸|场景|我应该关注)", ，命中后进入对应处理分支
        return "recommend" # 返回当前计算或渲染结果
    if re.search(r"(术语|定义|是什么|什么是|何谓|含义|概念|简称|缩写|全称|词条)", m):  # 条件判定：re.search(r"(术语|定义|是什么|什么是|何谓|含义|概念|简称|缩写|全称|，命中后进入对应处理分支
        return "term"  # 返回运行术语库，作为本步骤输出
    if re.search(r"(实例|要素|知识|查一下|有哪些|搜索|查找|定位|实例数据)", m):  # 条件判定：re.search(r"(实例|要素|知识|查一下|有哪些|搜索|查找|定位|实例数据)"，命中后进入对应处理分支
        return "instance"  # 返回知识实例，作为本步骤输出
    # 上下文兜底：当前页面暗示的意图
    hints = (context or {}).get("pageHints") or PAGE_HINTS.get((context or {}).get("page", ""), [])
    return hints[0] if hints else "general" # 返回当前计算或渲染结果


def extract_query(message: str) -> str: # 调用 extract_query：执行对应业务步骤
    """去掉问句套话，提取检索词。"""
    q = re.sub(r"(请|帮我|帮我查|我想知道|请问|查一下|查询|搜索|找一下|看看|告诉我|什么是|是什么|的定义|有哪些)", # 调用 sub：执行对应业务步骤
               "", message or "").strip() # 调用 strip：执行对应业务步骤
    q = re.sub(r"[?？。！!，,]+$", "", q).strip() # 调用 strip：执行对应业务步骤
    return q[:60] # 返回当前计算或渲染结果


def _cite(kind: str, id_: Any, label: str, path: str) -> dict:  # 定义 _cite：中文字段标签映射
    return {"kind": kind, "id": id_, "label": label, "path": path}  # 返回中文字段标签映射，作为本步骤输出


def query_terms(db: Session, q: str, mc: int, limit: int = 8) -> dict:  # 定义 query_terms：分页上限
    rows, total = term_repo.list_terms(db, search=q or None, language=None,  # 设定 总条数：总条数
                                       limit=limit, offset=0, max_clearance=mc)  # 设定 分页上限：最高密级权限、偏移量、分页上限
    items = [{"id": r["id"], "term": r["canonical"], "labelEn": r.get("labelEn"),  # 设定 数据条目：英文标签、运行术语库
              "definition": (r.get("definition") or "")[:180],  # 处理权威定义
              "rawQuote": (r.get("definition") or ""), "domain": r.get("domain"),  # 处理权威定义、领域来源
              "status": r.get("workflowStatus")} for r in rows]  # 处理状态
    cites = [_cite("term", r["id"], r["canonical"], f"/terms?q={r['id']}") for r in rows[:5]]  # 设定 cites：运行术语库
    text = f"术语库中匹配「{q}」共 {total} 条" if q else f"术语库共 {total} 条术语"  # 设定 text：总条数
    if items:  # 条件判定：数据条目，命中后进入对应处理分支
        text += "：" + "；".join(f"{r['term']}" + (f"（{r['labelEn']}）" if r.get("labelEn") else "") for r in items[:5])  # 设定 text +：英文标签、数据条目、运行术语库
    return {"type": "term", "title": "术语与本体", "items": items, "total": total,  # 返回标题、数据条目、总条数，作为本步骤输出
            "citations": cites, "text": text} # 映射 citations → cites, "text": text，用于筛选与中文展示


def query_instances(db: Session, q: str, mc: int, context: dict | None = None, # 调用 query_instances：执行对应业务步骤
                    limit: int = 8) -> dict:  # 设定 分页上限：分页上限
    """多字段精准检索真实知识实例，支持文号/视图范围识别。"""
    return cp.search_instances(db, q, mc, context, limit)  # 委托精准检索服务


def query_link(db: Session, q: str, mc: int, context: dict | None = None) -> dict: # 调用 query_link：执行对应业务步骤
    ctx = context or {} # 设定 ctx：保存当前步骤处理结果
    # 有实体名称或上下文实例时优先返回真实关系三元组（带证据出处）
    cleaned = re.sub(r"(请|帮我|查一下|查询|有哪些|有什么|哪些|与|和|的|关系|链路|关联|路径|上下游|怎么连|连接|节点|实体|？|\?|。)", " ", q or "")  # 去掉问句套话
    candidates = [c.strip() for c in cleaned.split() if len(c.strip()) >= 2]  # 候选实体词
    if ctx.get("instanceId") or any(cp._find_instance_ids(db, c, mc, limit=1) for c in candidates):  # 可定位到实例
        return cp.query_relation_facts(db, " ".join(candidates) or q, mc, ctx)  # 返回真实关系三元组
    if candidates and not re.search(r"(分布|类型|多少种)", q or ""):  # 有具体实体词但未命中实例
        r = cp.search_instances(db, " ".join(candidates), mc, ctx, limit=5)  # 返回相关真实实例
        r["text"] = f"未定位到「{' '.join(candidates)}」的实例关系，相关真实实例：" + r["text"]  # 明确边界
        return r  # 不回退到全图分布
    node_key = ctx.get("nodeKey") or "" # 调用 get：按键读取字段值
    # 尝试从问题里解析节点 id（如 i:123 / 实例123 / 本体456）
    m = re.search(r"(?:i|o|task|term)[:/](\d+)", q, re.IGNORECASE) or re.search(r"(\d{1,5})", q)
    if not node_key and m:  # 条件判定：not node_key and m:，命中后进入对应处理分支
        node_key = f"i:{m.group(1)}" # 调用 group：执行对应业务步骤
    if not node_key:  # 条件判定：not node_key:，命中后进入对应处理分支
        # 无起点时给全图规模摘要 + 关系类型分布
        row = db.execute(sql(
            "SELECT relation_code AS relation,count(*) n FROM ("  # 处理关系
            "SELECT relation_code FROM ontology_edge UNION ALL SELECT relation_code FROM instance_relation"  # 处理实例关系表、本体边表
            ") GROUP BY relation_code ORDER BY n DESC LIMIT 8" # 按业务契约完成当前步骤处理
        )).all() # 调用 all：执行对应业务步骤
        items = [{"relation": r[0], "count": r[1],  # 设定 数据条目：关系
                  "text": f"{r[0]} 关系共 {r[1]} 条"} for r in row] # 映射 text → f"{r[0]} 关系共 {r[1]} 条"} for r in row]，用于筛选与中文展示
        summary = "当前知识网关系类型分布：" + "；".join(f"{r['relation']} {r['count']}条" for r in items)  # 设定 summary：关系、数据条目
        return {"type": "link", "title": "链路关系", "items": items, "total": len(items),  # 返回标题、数据条目、总条数，作为本步骤输出
                "citations": [], "text": summary} # 映射 citations → [], "text": summary，用于筛选与中文展示
    sub = graph_repo.graph_subgraph(db, node_key=node_key, hops=2, relations=None, # 调用 graph_subgraph：执行对应业务步骤
                                     max_clearance=mc, max_nodes=120, max_tasks=80)  # 设定 最高密级权限：最高密级权限
    nodes = sub.get("nodes", []) # 调用 get：按键读取字段值
    edges = sub.get("edges", []) # 调用 get：按键读取字段值
    items = [{"id": n.get("id"), "label": n.get("label"), "kind": n.get("kind"),  # 设定 数据条目：中文字段标签映射
              "text": f"{n.get('label') or '节点'}（{n.get('kind') or '要素'}）"} for n in nodes[:12]]  # 处理中文字段标签映射
    cites = [] # 设定 cites：保存当前步骤处理结果
    for n in nodes[:5]:  # 遍历处理：n in nodes[:5]:，逐项执行下方逻辑
        nid = str(n.get("id", "")) # 调用 get：按键读取字段值
        if nid.startswith("i:"):  # 条件判定：nid.startswith("i:"):，命中后进入对应处理分支
            cites.append(_cite("instance", nid[2:], n.get("label") or nid, f"/instances?id={nid[2:]}"))  # 设定 知识实例、中文字段标签映射：知识实例、中文字段标签映射
    text = f"节点 {node_key} 的 2 跳链路包含 {len(nodes)} 个节点、{len(edges)} 条关系" # 调用 len：获取集合长度
    if items:  # 条件判定：数据条目，命中后进入对应处理分支
        text += "：" + "；".join(str(r["label"]) for r in items[:8])  # 设定 text +：数据条目、中文字段标签映射
    return {"type": "link", "title": "链路关系", "items": items, "total": len(nodes),  # 返回标题、数据条目、总条数，作为本步骤输出
            "citations": cites, "text": text, "stats": sub.get("stats")} # 映射 citations → cites, "text": text, "stats": sub.get("stats")，用于筛选与中文展示


def query_evidence(db: Session, q: str, mc: int, context: dict | None = None) -> dict: # 调用 query_evidence：执行对应业务步骤
    m = re.search(r"(\d{1,6})", q or "") # 调用 search：执行对应业务步骤
    iid = (context or {}).get("instanceId") or (int(m.group(1)) if m else None)  # 设定 iid：知识实例标识
    if not iid:  # 条件判定：not iid:，命中后进入对应处理分支
        rows = db.execute(sql( # 调用 sql：执行对应业务步骤
            "SELECT i.id,i.label,count(e.id) n FROM instance i "  # 处理知识实例、中文字段标签映射
            "LEFT JOIN evidence e ON e.instance_id=i.id "  # 设定 证据锚点：证据锚点
            "WHERE i.classification<=:mc AND i.deleted_at IS NULL "  # 设定 密级：软删除时间
            "GROUP BY i.id HAVING n>0 ORDER BY n DESC LIMIT 8"), {"mc": mc}).all() # 调用 all：执行对应业务步骤
        items = [{"id": r[0], "label": r[1], "evidenceCount": r[2],  # 设定 数据条目：中文字段标签映射
                  "text": f"{r[1]} 有 {r[2]} 条证据"} for r in rows] # 映射 text → f"{r[1]} 有 {r[2]} 条证据"} for r in rows]，用于筛选与中文展示
        text = "证据最充分的知识实例：" + "；".join(f"{r['label']}({r['evidenceCount']}条)" for r in items)  # 设定 text：数据条目、中文字段标签映射
        return {"type": "evidence", "title": "证据溯源", "items": items, "total": len(items),  # 返回证据锚点、标题、数据条目，作为本步骤输出
                "citations": [_cite("instance", r["id"], r["label"], f"/instances?id={r['id']}") for r in items[:5]],  # 设定 知识实例、中文字段标签映射：数据条目
                "text": text} # 映射 text → text，用于筛选与中文展示
    ev = instance_repo.evidence_chain(db, int(iid))  # 设定 ev：知识实例仓储
    # 保留完整原文 rawQuote 供事实保真层逐字回显；quote 仅用于短摘要
    items = [{"quote": (e.get("quote") or "")[:160],
              "rawQuote": (e.get("quote") or e.get("para_text") or ""), # 映射 rawQuote → (e.get("quote") or e.get("para_text") or "")，用于筛选与中文展示
              "doc": e.get("doc_title"), # 映射 doc → e.get("doc_title")，用于筛选与中文展示
              "page": e.get("page_no"), "paragraph": e.get("paragraph_id")} for e in ev[:8]]  # 处理页码
    cites = [_cite("instance", iid, f"实例{iid}证据", f"/instances?id={iid}")]  # 设定 cites：知识实例
    text = f"实例 {iid} 共 {len(ev)} 条证据" + ("：" + "；".join(str(e["quote"])[:60] for e in items[:3]) if items else "")  # 设定 text：数据条目
    return {"type": "evidence", "title": "证据溯源", "items": items, "total": len(ev),  # 返回证据锚点、标题、数据条目，作为本步骤输出
            "citations": cites, "text": text} # 映射 citations → cites, "text": text，用于筛选与中文展示


def query_view(db: Session, q: str, mc: int, context: dict | None = None) -> dict: # 调用 query_view：执行对应业务步骤
    ctx = context or {} # 设定 ctx：保存当前步骤处理结果
    code = cp.find_view_code(q, db) or ctx.get("viewCode") or ""  # 支持 52 视图全部前缀并对齐大小写
    if code:  # 命中视图码时返回真实投影统计与样本
        return cp.query_view_facts(db, code, mc)  # 精确视图事实
    views = view_repo.list_views(db, viewpoint_id=None, coverage=None) # 调用 list_views：执行对应业务步骤
    items = [{"code": v.get("code"), "name": v.get("name_zh") or v.get("name"),  # 设定 数据条目：编码、名称
              "viewpoint": v.get("coverage_label") or v.get("viewpoint"), # 映射 viewpoint → v.get("coverage_label") or v.get("viewpoint")，用于筛选与中文展示
              "text": f"{v.get('code')} {v.get('name_zh') or v.get('name') or ''}"} for v in views[:12]]  # 处理编码、名称
    text = f"系统共 {len(views)} 个 DoDAF 视图，例如：" + "；".join(f"{r['code']} {r['name']}" for r in items[:6])  # 设定 text：数据条目、编码、名称
    return {"type": "view", "title": "视图模型", "items": items, "total": len(views),  # 返回标题、数据条目、总条数，作为本步骤输出
            "citations": [], "text": text} # 映射 citations → [], "text": text，用于筛选与中文展示


STATS_LABELS = { # 定义模块级常量 STATS_LABELS，约束处理边界
    "document": "文档", "term": "术语", "ontology_node": "本体节点",  # 处理本体节点表、浏览器文档对象、运行术语库
    "instance": "知识实例", "instance_relation": "实例关系",  # 处理实例关系表、知识实例
    "term_alignment_candidate": "术语对齐候选", "task_ontology_node": "任务本体节点", # 映射 term_alignment_candidate → 术语对齐候选", "task_ontology_node": "任务本体节点，用于筛选与中文展示
}


def query_stats(db: Session, mc: int) -> dict: # 调用 query_stats：执行对应业务步骤
    tables = ["document", "term", "ontology_node", "instance", "instance_relation",  # 设定 tables：实例关系表、本体节点表、浏览器文档对象
              "term_alignment_candidate", "task_ontology_node"] # 按业务契约完成当前步骤处理
    items = []  # 设定 数据条目：数据条目
    for t in tables:  # 遍历处理：t in tables:，逐项执行下方逻辑
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            n = db.execute(sql(f"SELECT count(*) FROM {t} WHERE " # 调用 count：执行对应业务步骤
                                + ("classification<=:mc AND deleted_at IS NULL" if t in ("document", "term", "instance")  # 设定 密级：软删除时间、浏览器文档对象、知识实例
                                   else "1=1")), {"mc": mc}).scalar_one() # 调用 scalar_one：执行对应业务步骤
            # table 保留英文供 SQL 溯源，label 为中文供模型逐字引用（防止照搬英文表名）
            label = STATS_LABELS.get(t, t)
            items.append({"table": t, "label": label, "count": n,  # 处理数据条目、中文字段标签映射
                          "text": f"{label}共 {n} 条"})  # 处理中文字段标签映射
        except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            pass  # 处理pass
    text = "知识底座现状：" + "；".join(f"{r['label']} {r['count']}" for r in items)  # 设定 text：数据条目、中文字段标签映射
    return {"type": "stats", "title": "数据统计", "items": items, "total": len(items),  # 返回标题、数据条目、总条数，作为本步骤输出
            "citations": [], "text": text} # 映射 citations → [], "text": text，用于筛选与中文展示


def query_recommend(db: Session, q: str, mc: int, context: dict | None = None) -> dict: # 调用 query_recommend：执行对应业务步骤
    ctx = context or {} # 设定 ctx：保存当前步骤处理结果
    page = ctx.get("page", "")  # 接收页码入参，供本步骤按该维度处理
    hints = PAGE_HINTS.get(page, ["term", "instance"])  # 设定 hints：知识实例、运行术语库、页码
    results = [] # 设定 results：保存当前步骤处理结果
    if "term" in hints:  # 条件判定：运行术语库，命中后进入对应处理分支
        results.append(query_terms(db, extract_query(q), mc, limit=4))  # 设定 分页上限：分页上限
    if "instance" in hints or not results:  # 条件判定：知识实例，命中后进入对应处理分支
        results.append(query_instances(db, extract_query(q), mc, context, limit=4))  # 设定 分页上限：分页上限
    if "link" in hints:  # 条件判定："link" in hints:，命中后进入对应处理分支
        results.append(query_link(db, q, mc, context)) # 调用 query_link：执行对应业务步骤
    items = [{"kind": r["type"], "title": r["title"], "text": r["text"][:120],  # 设定 数据条目：标题
              "sample": r["items"][:3]} for r in results]  # 处理数据条目
    cites = [] # 设定 cites：保存当前步骤处理结果
    for r in results:  # 遍历处理：r in results:，逐项执行下方逻辑
        cites.extend(r.get("citations", [])[:2]) # 调用 get：按键读取字段值
    text = f"结合当前「{page or '工作台'}」场景，建议关注：" + "；".join(r["text"][:80] for r in results)  # 设定 text：页码
    return {"type": "recommend", "title": "场景推荐", "items": items, "total": len(items),  # 返回标题、数据条目、总条数，作为本步骤输出
            "citations": cites[:6], "text": text, "detail": results} # 映射 citations → cites[:6], "text": text, "detail": results，用于筛选与中文展示


def query_statements(db: Session, message: str, mc: int,  # M41：规定级条令知识检索工具
                     context: dict | None = None) -> dict:
    """把条令知识条目转换为对话助手可用的统一事实结构。"""
    res = dss.query_from_question(db, message, max_clearance=mc, limit=6)  # 五槽解析与检索
    items, citations, lines = [], [], []  # 初始化事实、引用与确定性文本
    for s in res["items"]:  # 遍历真实规定条目
        doc = s.get("docNo") or s.get("documentTitle") or "条令"  # 文号或标题
        page = s.get("pageNo")  # 页码
        head = f"{doc} P{page}" if page else str(doc)  # 出处标签
        slots = [f"{k}={s[k]}" for k in ("subject", "task", "rule", "condition", "effect") if s.get(k)]  # 非空槽位
        text = "；".join(f"{dss.SLOT_LABELS[k]}：{s[k]}" for k in ("subject", "task", "rule", "condition", "effect") if s.get(k))  # 五核心槽中文表述
        ext = "；".join(f"{dss.EXTENDED_LABELS[k]}：{s[k]}" for k in dss.EXTENDED_LABELS if s.get(k))  # M42 扩展维度
        if ext:  # 存在扩展维度时并入确定性回显
            text = f"{text}；{ext}"  # 拼接扩展维度
        strength = dss.STRENGTH_LABELS.get(s.get("normative_strength"))  # 规范强度中文标签
        items.append({"id": s["id"], "label": head, "text": text,  # 事实项
                      "meta": {"doc": head, "page": page, "label": head},  # 出处元数据
                      "statement": s})  # 完整条目 DTO
        citations.append(_cite("statement", s["id"], f"{head} 条令规定", "/statements"))  # 可跳转引用
        lines.append(f"· {head}：{text}（原文：{s['statementText'][:120]}）")  # 确定性回显
    prefix = "【条令规定】按五核心槽与八扩展维度解析，逐条列出真实条令规定："  # 前缀
    if not items:  # 空态诚实告知
        prefix = "【条令规定】未在真实条令条目中检索到匹配的规定，可以换用装备、任务或文号再查。"  # 明确空态
    return {"type": "statement", "title": "条令规定", "items": items,  # 统一工具结构
            "total": res["total"], "citations": citations[:6],  # 总数与引用
            "text": "\n".join([prefix, *lines]), "parsed": res["parsed"],  # 确定性文本与解析条件
            "relaxed": res["relaxed"]}  # 是否放宽检索


TOOL_DISPATCH = { # 定义模块级常量 TOOL_DISPATCH，约束处理边界
    "statement": lambda db, q, mc, ctx: query_statements(db, q, mc, ctx),  # M41：规定级条目
    "term": lambda db, q, mc, ctx: query_terms(db, re.sub(r"^(术语|概念|词条|简称|缩写)\s*", "", extract_query(q)), mc),  # 清洗术语问句前缀
    "instance": lambda db, q, mc, ctx: query_instances(db, extract_query(q), mc, ctx),  # 处理知识实例
    "link": lambda db, q, mc, ctx: query_link(db, q, mc, ctx), # 映射 link → lambda db, q, mc, ctx: query_link(db, q, mc, ctx)，用于筛选与中文展示
    "evidence": lambda db, q, mc, ctx: query_evidence(db, q, mc, ctx),  # 处理证据锚点
    "view": lambda db, q, mc, ctx: query_view(db, q, mc, ctx),  # 处理视图
    "document": lambda db, q, mc, ctx: cp.query_document(db, q, mc),  # 条令档案精准检索
    "stats": lambda db, q, mc, ctx: query_stats(db, mc), # 映射 stats → lambda db, q, mc, ctx: query_stats(db, mc)，用于筛选与中文展示
    "recommend": lambda db, q, mc, ctx: query_recommend(db, q, mc, ctx), # 映射 recommend → lambda db, q, mc, ctx: query_recommend(db, q, mc, ctx)，用于筛选与中文展示
}


def run_tool(intent: str, db: Session, message: str, mc: int, # 调用 run_tool：执行对应业务步骤
             context: dict | None = None) -> dict: # 接口入参 context，由调用方按契约传入
    fn = TOOL_DISPATCH.get(intent) # 调用 get：按键读取字段值
    if not fn:  # 条件判定：not fn:，命中后进入对应处理分支
        # general：优先术语，其次实例
        r = query_terms(db, extract_query(message), mc, limit=5)
        if not r["items"]:  # 条件判定：数据条目，命中后进入对应处理分支
            r = query_instances(db, extract_query(message), mc, context, limit=5)  # 设定 r：分页上限
        return r # 返回当前计算或渲染结果
    return fn(db, message, mc, context or {}) # 调用 fn：执行对应业务步骤

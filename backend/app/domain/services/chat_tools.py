"""对话助手的确定性检索工具层（M19）。

设计原则：知识准确性全部来自已有 repo / SQL，模型只做语言组织。
每个工具返回统一结构 {type, title, items, citations, text}，其中：
- items：结构化事实（供模型引用、供前端渲染）
- citations：可跳转引用 {kind, id, label, path}
- text：无需模型时的确定性兜底描述
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from app.infrastructure.repositories import graph_repo, instance_repo, term_repo, view_repo

# 意图 → 中文名
INTENT_LABELS = {
    "term": "术语查询", "instance": "知识实例", "link": "链路关系",
    "evidence": "证据溯源", "view": "视图模型", "recommend": "场景推荐",
    "stats": "数据统计", "general": "知识问答",
}

# 场景上下文：页面 → 相关工具
PAGE_HINTS = {
    "/documents": ["term", "instance"], "/alignment": ["term"],
    "/terms": ["term"], "/task-ontology": ["link", "instance"],
    "/extraction": ["instance"], "/review": ["instance", "evidence"],
    "/instances": ["instance", "evidence"], "/views": ["view", "instance"],
    "/graph": ["link", "instance"], "/impact": ["link", "instance"],
    "/subsets": ["view", "instance"], "/": ["stats", "recommend"],
}


def detect_intent(message: str, context: dict | None = None) -> str:
    """规则优先的意图识别（确定性、零延迟、可测试）。"""
    m = (message or "").strip()
    if re.search(r"(多少|数量|统计|覆盖|有几个|总数|概览|规模|分布)", m):
        return "stats"
    if re.search(r"(证据|出处|来源|依据|引用|哪段|原文|锚点|追溯)", m):
        return "evidence"
    if re.search(r"(链路|关系|关联|上下游|怎么连|连接|路径|邻居|依赖|影响|拓扑)", m):
        return "link"
    if re.search(r"(视图|OV-|SV-|AV-|DIV-|DoDAF|矩阵|模型)", m, re.IGNORECASE):
        return "view"
    if re.search(r"(推荐|相关|建议|还应该|接下来|延伸|场景|我应该关注)", m):
        return "recommend"
    if re.search(r"(术语|定义|是什么|什么是|何谓|含义|概念|简称|缩写|全称|词条)", m):
        return "term"
    if re.search(r"(实例|要素|知识|查一下|有哪些|搜索|查找|定位|实例数据)", m):
        return "instance"
    # 上下文兜底：当前页面暗示的意图
    hints = (context or {}).get("pageHints") or PAGE_HINTS.get((context or {}).get("page", ""), [])
    return hints[0] if hints else "general"


def extract_query(message: str) -> str:
    """去掉问句套话，提取检索词。"""
    q = re.sub(r"(请|帮我|帮我查|我想知道|请问|查一下|查询|搜索|找一下|看看|告诉我|什么是|是什么|的定义|有哪些)",
               "", message or "").strip()
    q = re.sub(r"[?？。！!，,]+$", "", q).strip()
    return q[:60]


def _cite(kind: str, id_: Any, label: str, path: str) -> dict:
    return {"kind": kind, "id": id_, "label": label, "path": path}


def query_terms(db: Session, q: str, mc: int, limit: int = 8) -> dict:
    rows, total = term_repo.list_terms(db, search=q or None, language=None,
                                       limit=limit, offset=0, max_clearance=mc)
    items = [{"id": r["id"], "term": r["canonical"], "labelEn": r.get("labelEn"),
              "definition": (r.get("definition") or "")[:180],
              "rawQuote": (r.get("definition") or ""), "domain": r.get("domain"),
              "status": r.get("workflowStatus")} for r in rows]
    cites = [_cite("term", r["id"], r["canonical"], f"/terms?q={r['id']}") for r in rows[:5]]
    text = f"术语库中匹配「{q}」共 {total} 条" if q else f"术语库共 {total} 条术语"
    if items:
        text += "：" + "；".join(f"{r['term']}" + (f"（{r['labelEn']}）" if r.get("labelEn") else "") for r in items[:5])
    return {"type": "term", "title": "术语与本体", "items": items, "total": total,
            "citations": cites, "text": text}


def query_instances(db: Session, q: str, mc: int, context: dict | None = None,
                    limit: int = 8) -> dict:
    ctx = context or {}
    rows, total = instance_repo.search(
        db, max_clearance=mc, view_code=ctx.get("viewCode") or None,
        node_id=None, domain_group=None, task_code=None, q=q or None,
        review_status=None, lifecycle_state=None, limit=limit, offset=0,
    )
    items = [{"id": r["id"], "label": r.get("label"), "layer": r.get("layer"),
              "lifecycle": r.get("lifecycle_state"), "confidence": r.get("confidence"),
              "text": f"{r.get('label') or '知识实例'}（{r.get('layer') or '要素'}，"
                      f"{r.get('lifecycle_state') or '在用'}）"}
             for r in rows]
    cites = [_cite("instance", r["id"], r.get("label") or f"实例{r['id']}",
                   f"/instances?id={r['id']}") for r in rows[:5]]
    text = f"匹配「{q}」的知识实例共 {total} 条" if q else f"知识实例共 {total} 条"
    if items:
        text += "：" + "；".join(str(r["label"]) for r in items[:5])
    return {"type": "instance", "title": "知识实例", "items": items, "total": total,
            "citations": cites, "text": text}


def query_link(db: Session, q: str, mc: int, context: dict | None = None) -> dict:
    ctx = context or {}
    node_key = ctx.get("nodeKey") or ""
    # 尝试从问题里解析节点 id（如 i:123 / 实例123 / 本体456）
    m = re.search(r"(?:i|o|task|term)[:/](\d+)", q, re.IGNORECASE) or re.search(r"(\d{1,5})", q)
    if not node_key and m:
        node_key = f"i:{m.group(1)}"
    if not node_key:
        # 无起点时给全图规模摘要 + 关系类型分布
        row = db.execute(sql(
            "SELECT relation_code AS relation,count(*) n FROM ("
            "SELECT relation_code FROM ontology_edge UNION ALL SELECT relation_code FROM instance_relation"
            ") GROUP BY relation_code ORDER BY n DESC LIMIT 8"
        )).all()
        items = [{"relation": r[0], "count": r[1],
                  "text": f"{r[0]} 关系共 {r[1]} 条"} for r in row]
        summary = "当前知识网关系类型分布：" + "；".join(f"{r['relation']} {r['count']}条" for r in items)
        return {"type": "link", "title": "链路关系", "items": items, "total": len(items),
                "citations": [], "text": summary}
    sub = graph_repo.graph_subgraph(db, node_key=node_key, hops=2, relations=None,
                                     max_clearance=mc, max_nodes=120, max_tasks=80)
    nodes = sub.get("nodes", [])
    edges = sub.get("edges", [])
    items = [{"id": n.get("id"), "label": n.get("label"), "kind": n.get("kind"),
              "text": f"{n.get('label') or '节点'}（{n.get('kind') or '要素'}）"} for n in nodes[:12]]
    cites = []
    for n in nodes[:5]:
        nid = str(n.get("id", ""))
        if nid.startswith("i:"):
            cites.append(_cite("instance", nid[2:], n.get("label") or nid, f"/instances?id={nid[2:]}"))
    text = f"节点 {node_key} 的 2 跳链路包含 {len(nodes)} 个节点、{len(edges)} 条关系"
    if items:
        text += "：" + "；".join(str(r["label"]) for r in items[:8])
    return {"type": "link", "title": "链路关系", "items": items, "total": len(nodes),
            "citations": cites, "text": text, "stats": sub.get("stats")}


def query_evidence(db: Session, q: str, mc: int, context: dict | None = None) -> dict:
    m = re.search(r"(\d{1,6})", q or "")
    iid = (context or {}).get("instanceId") or (int(m.group(1)) if m else None)
    if not iid:
        rows = db.execute(sql(
            "SELECT i.id,i.label,count(e.id) n FROM instance i "
            "LEFT JOIN evidence e ON e.instance_id=i.id "
            "WHERE i.classification<=:mc AND i.deleted_at IS NULL "
            "GROUP BY i.id HAVING n>0 ORDER BY n DESC LIMIT 8"), {"mc": mc}).all()
        items = [{"id": r[0], "label": r[1], "evidenceCount": r[2],
                  "text": f"{r[1]} 有 {r[2]} 条证据"} for r in rows]
        text = "证据最充分的知识实例：" + "；".join(f"{r['label']}({r['evidenceCount']}条)" for r in items)
        return {"type": "evidence", "title": "证据溯源", "items": items, "total": len(items),
                "citations": [_cite("instance", r["id"], r["label"], f"/instances?id={r['id']}") for r in items[:5]],
                "text": text}
    ev = instance_repo.evidence_chain(db, int(iid))
    # 保留完整原文 rawQuote 供事实保真层逐字回显；quote 仅用于短摘要
    items = [{"quote": (e.get("quote") or "")[:160],
              "rawQuote": (e.get("quote") or e.get("para_text") or ""),
              "doc": e.get("doc_title"),
              "page": e.get("page_no"), "paragraph": e.get("paragraph_id")} for e in ev[:8]]
    cites = [_cite("instance", iid, f"实例{iid}证据", f"/instances?id={iid}")]
    text = f"实例 {iid} 共 {len(ev)} 条证据" + ("：" + "；".join(str(e["quote"])[:60] for e in items[:3]) if items else "")
    return {"type": "evidence", "title": "证据溯源", "items": items, "total": len(ev),
            "citations": cites, "text": text}


def query_view(db: Session, q: str, mc: int, context: dict | None = None) -> dict:
    ctx = context or {}
    code = ctx.get("viewCode") or ""
    m = re.search(r"\b(OV|SV|AV|DIV)-?\d+[A-Za-z]?\b", q, re.IGNORECASE)
    if m:
        code = m.group(0).upper().replace("OV", "OV-", 1) if "-" not in m.group(0) else m.group(0).upper()
    if code:
        v = view_repo.get_view(db, code)
        if v:
            name = v.get("name_zh") or v.get("name")
            vp = v.get("coverage_label") or v.get("viewpoint") or "视图"
            items = [{"code": v.get("code"), "name": name,
                      "viewpoint": vp, "presentation": v.get("mode") or v.get("presentation"),
                      "text": f"{v.get('code')} {name}（{vp}）"}]
            return {"type": "view", "title": f"视图 {code}", "items": items, "total": 1,
                    "citations": [_cite("view", code, name or code, f"/views?code={code}")],
                    "text": f"{code}：{name}（{vp}）"}
    views = view_repo.list_views(db, viewpoint_id=None, coverage=None)
    items = [{"code": v.get("code"), "name": v.get("name_zh") or v.get("name"),
              "viewpoint": v.get("coverage_label") or v.get("viewpoint"),
              "text": f"{v.get('code')} {v.get('name_zh') or v.get('name') or ''}"} for v in views[:12]]
    text = f"系统共 {len(views)} 个 DoDAF 视图，例如：" + "；".join(f"{r['code']} {r['name']}" for r in items[:6])
    return {"type": "view", "title": "视图模型", "items": items, "total": len(views),
            "citations": [], "text": text}


STATS_LABELS = {
    "document": "文档", "term": "术语", "ontology_node": "本体节点",
    "instance": "知识实例", "instance_relation": "实例关系",
    "term_alignment_candidate": "术语对齐候选", "task_ontology_node": "任务本体节点",
}


def query_stats(db: Session, mc: int) -> dict:
    tables = ["document", "term", "ontology_node", "instance", "instance_relation",
              "term_alignment_candidate", "task_ontology_node"]
    items = []
    for t in tables:
        try:
            n = db.execute(sql(f"SELECT count(*) FROM {t} WHERE "
                                + ("classification<=:mc AND deleted_at IS NULL" if t in ("document", "term", "instance")
                                   else "1=1")), {"mc": mc}).scalar_one()
            # table 保留英文供 SQL 溯源，label 为中文供模型逐字引用（防止照搬英文表名）
            label = STATS_LABELS.get(t, t)
            items.append({"table": t, "label": label, "count": n,
                          "text": f"{label}共 {n} 条"})
        except Exception:
            pass
    text = "知识底座现状：" + "；".join(f"{r['label']} {r['count']}" for r in items)
    return {"type": "stats", "title": "数据统计", "items": items, "total": len(items),
            "citations": [], "text": text}


def query_recommend(db: Session, q: str, mc: int, context: dict | None = None) -> dict:
    ctx = context or {}
    page = ctx.get("page", "")
    hints = PAGE_HINTS.get(page, ["term", "instance"])
    results = []
    if "term" in hints:
        results.append(query_terms(db, extract_query(q), mc, limit=4))
    if "instance" in hints or not results:
        results.append(query_instances(db, extract_query(q), mc, context, limit=4))
    if "link" in hints:
        results.append(query_link(db, q, mc, context))
    items = [{"kind": r["type"], "title": r["title"], "text": r["text"][:120],
              "sample": r["items"][:3]} for r in results]
    cites = []
    for r in results:
        cites.extend(r.get("citations", [])[:2])
    text = f"结合当前「{page or '工作台'}」场景，建议关注：" + "；".join(r["text"][:80] for r in results)
    return {"type": "recommend", "title": "场景推荐", "items": items, "total": len(items),
            "citations": cites[:6], "text": text, "detail": results}


TOOL_DISPATCH = {
    "term": lambda db, q, mc, ctx: query_terms(db, extract_query(q), mc),
    "instance": lambda db, q, mc, ctx: query_instances(db, extract_query(q), mc, ctx),
    "link": lambda db, q, mc, ctx: query_link(db, q, mc, ctx),
    "evidence": lambda db, q, mc, ctx: query_evidence(db, q, mc, ctx),
    "view": lambda db, q, mc, ctx: query_view(db, q, mc, ctx),
    "stats": lambda db, q, mc, ctx: query_stats(db, mc),
    "recommend": lambda db, q, mc, ctx: query_recommend(db, q, mc, ctx),
}


def run_tool(intent: str, db: Session, message: str, mc: int,
             context: dict | None = None) -> dict:
    fn = TOOL_DISPATCH.get(intent)
    if not fn:
        # general：优先术语，其次实例
        r = query_terms(db, extract_query(message), mc, limit=5)
        if not r["items"]:
            r = query_instances(db, extract_query(message), mc, context, limit=5)
        return r
    return fn(db, message, mc, context or {})

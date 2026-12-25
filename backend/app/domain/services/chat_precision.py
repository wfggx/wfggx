"""智能问答精准检索增强（M37）。

目标：让回答严格落在真实库对象上，覆盖四类高频提问：
1) 指定条令（ADRP 1-03 / ATP 3-21.21 等）的画像、实例、关系与视图覆盖；
2) 指定 DoDAF 视图（OV-5b / AV-2 等）的真实实例数、关系数与样本；
3) 指定术语/实例标签的真实关系三元组（源 — 关系码 — 目标 + 证据出处）；
4) 按标签、英文名、定义、本体锚点多字段检索知识实例（精确优先）。

所有事实均来自 SQL 查询结果，不生成未在库中出现过的名称或数字。
"""
from __future__ import annotations  # 延迟注解求值

import re  # 正则解析文号与视图码

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

from app.domain.services import projection_service  # 真实视图投影

# 条令文号：ADRP 1-03 / ATP 3-21.21 / JP 1-02 / FM 3-0 等
DOC_NO_RE = re.compile(r"\b(?:ADRP|ATP|FM|AR|MCRP|NTTP|AFTTP|JP|TC|DAFM)\s*\d+[-\.]\d+(?:\.\d+)?(?:\s*\([A-Za-z]+\))?\b", re.IGNORECASE)  # 文号正则
# DoDAF 视图码：OV-5b / AV-2 / SV-10c / SvcV-4 / DIV-1 等
VIEW_CODE_RE = re.compile(r"\b(?:AV|CV|DIV|OV|PV|SvcV|StdV|SV)-\d+[A-Za-z]?\b", re.IGNORECASE)  # 视图码正则


def find_doc_no(message: str) -> str | None:  # 从问题中提取文号
    """识别用户问题中提到的正式条令文号。"""
    m = DOC_NO_RE.search(message or "")  # 首个命中
    return m.group(0).strip().upper() if m else None  # 规范化大写


def find_view_code(message: str, db: Session | None = None) -> str | None:  # 从问题中提取视图码
    """识别用户问题中提到的 DoDAF 视图代号，并按库中正式大小写规范化。"""
    m = VIEW_CODE_RE.search(message or "")  # 首个命中
    if not m:  # 无命中
        return None  # 返回空
    raw = m.group(0)  # 原文
    if db is not None:  # 有会话时按库中真实编码对齐，避免 OV-5B ≠ OV-5b
        row = db.execute(text("SELECT code FROM dodaf_view WHERE LOWER(code)=LOWER(:c) LIMIT 1"),
                         {"c": raw}).first()  # 大小写无关匹配
        if row:  # 命中正式视图
            return str(row[0])  # 返回库中规范编码
    return raw.upper().replace("SVCV-", "SvcV-")  # 兜底规范化前缀


def _cite(kind: str, id_: object, label: str, path: str) -> dict:  # 统一引用结构
    return {"kind": kind, "id": id_, "label": label, "path": path}  # 返回引用


def _doc_row(db: Session, doc_no: str, mc: int) -> dict | None:  # 查询条令画像
    """按文号查找当前密级可见的正式文档及其已确认画像。"""
    row = db.execute(text(  # 关联文档与画像
        "SELECT d.id, d.title, d.doc_no, d.revision_no, d.issuing_org, d.effective_from, "  # 文档属性
        "d.classification, d.language, p.profile_status, p.domain_tags_json, "  # 画像属性
        "p.business_types_json, p.level_tags_json "  # 三维标签
        "FROM document d "  # 文档表
        "LEFT JOIN document_version v ON v.id=(SELECT id FROM document_version "  # 最新版本
        "  WHERE document_id=d.id ORDER BY version_no DESC, id DESC LIMIT 1) "  # 版本排序
        "LEFT JOIN doctrine_profile p ON p.version_id=v.id "  # 画像表
        "WHERE UPPER(d.doc_no)=:dn AND d.deleted_at IS NULL AND d.classification<=:mc "  # 文号与权限过滤
        "ORDER BY (SELECT COUNT(*) FROM instance i JOIN document_version iv ON iv.id=i.version_id "  # 同文号时优先已有真实实例的正式文档
        "  WHERE iv.document_id=d.id AND i.deleted_at IS NULL) DESC, d.id DESC LIMIT 1"
    ), {"dn": doc_no, "mc": mc}).mappings().first()  # 单行
    return dict(row) if row else None  # 返回字典


def query_document(db: Session, message: str, mc: int) -> dict:  # 文档维度精确问答
    """回答指定条令的画像、实例规模、关系规模与视图覆盖。"""
    doc_no = find_doc_no(message)  # 提取文号
    row = _doc_row(db, doc_no, mc) if doc_no else None  # 查询文档
    if not row:  # 未命中正式文档
        return {"type": "document", "title": "条令档案", "items": [], "total": 0,  # 明确空结果
                "citations": [], "text": f"当前知识库中未找到文号「{doc_no or '指定条令'}」的可见文档"}  # 不臆造
    did = int(row["id"])  # 文档编号
    inst = db.execute(text(  # 统计该文档的真实实例
        "SELECT COUNT(*) FROM instance i JOIN document_version dv ON dv.id=i.version_id "  # 实例与版本
        "WHERE dv.document_id=:d AND i.deleted_at IS NULL AND i.classification<=:mc"  # 过滤条件
    ), {"d": did, "mc": mc}).scalar_one()  # 计数
    rel = db.execute(text(  # 统计该文档实例之间的真实关系
        "SELECT COUNT(*) FROM instance_relation r "  # 关系表
        "JOIN instance i1 ON i1.id=r.source_id JOIN document_version dv1 ON dv1.id=i1.version_id "  # 源实例版本
        "JOIN instance i2 ON i2.id=r.target_id JOIN document_version dv2 ON dv2.id=i2.version_id "  # 目标实例版本
        "WHERE dv1.document_id=:d AND dv2.document_id=:d AND i1.classification<=:mc AND i2.classification<=:mc"  # 同文档
    ), {"d": did, "mc": mc}).scalar_one()  # 计数
    views = [r[0] for r in db.execute(text(  # 该文档实例覆盖的视图
        "SELECT DISTINCT iv.view_code FROM instance_view iv "  # 视图归属
        "JOIN instance i ON i.id=iv.instance_id JOIN document_version dv ON dv.id=i.version_id "  # 关联文档
        "WHERE dv.document_id=:d AND i.classification<=:mc ORDER BY iv.view_code"  # 过滤
    ), {"d": did, "mc": mc}).all()]  # 视图列表
    samples = [r[0] for r in db.execute(text(  # 该文档真实实例样本
        "SELECT i.label FROM instance i JOIN document_version dv ON dv.id=i.version_id "  # 实例与版本
        "WHERE dv.document_id=:d AND i.deleted_at IS NULL AND i.classification<=:mc "  # 过滤
        "ORDER BY i.id LIMIT 8"  # 稳定取前 8 条
    ), {"d": did, "mc": mc}).all()]  # 名称列表
    facts = [  # 事实条目，供逐句锚定；规模与样本靠前，保证前 5 条即覆盖核心问题
        {"label": "条令标题", "rawQuote": row["title"], "doc": row["doc_no"]},  # 真实标题
        {"label": "知识实例", "rawQuote": f"{row['doc_no']} 知识实例 {inst} 条", "doc": row["doc_no"]},  # 真实实例数
        {"label": "实例关系", "rawQuote": f"{row['doc_no']} 实例关系 {rel} 条", "doc": row["doc_no"]},  # 真实关系数
        {"label": "视图覆盖", "rawQuote": f"覆盖视图 {len(views)} 个：{'、'.join(views[:12]) or '暂无'}", "doc": row["doc_no"]},  # 真实视图覆盖
    ]  # 事实列表
    if samples:  # 有实例样本时靠前展示，确保「有哪些实例」问题能直接命中
        facts.append({"label": "实例样本", "rawQuote": f"知识实例包括：{'、'.join(str(s) for s in samples)}",  # 真实样本
                      "doc": row["doc_no"]})  # 出处
    facts.extend([  # 画像属性事实
        {"label": "发布机构", "rawQuote": f"发布机构：{row['issuing_org'] or '未登记'}", "doc": row["doc_no"]},  # 真实机构
        {"label": "生效日期", "rawQuote": f"生效日期：{row['effective_from'] or '未登记'}", "doc": row["doc_no"]},  # 真实日期
        {"label": "画像状态", "rawQuote": f"画像状态：{row['profile_status'] or '未建立'}", "doc": row["doc_no"]},  # 真实状态
    ])  # 追加事实
    summary = f"{row['doc_no']}：{row['title']}；知识实例 {inst} 条，实例关系 {rel} 条，覆盖视图 {len(views)} 个"  # 摘要
    return {"type": "document", "title": f"条令档案 {row['doc_no']}", "items": facts,  # 返回结果
            "total": len(facts), "citations": [_cite("document", did, row["doc_no"], f"/documents?id={did}")],  # 引用
            "text": summary}  # 摘要文本


def query_view_facts(db: Session, code: str, mc: int) -> dict:  # 视图维度精确问答
    """返回指定 DoDAF 视图的真实投影统计与样本关系。"""
    p = projection_service.projection(db, code, mc)  # 真实投影
    rels = p.get("relationCount", 0)  # 关系条数
    inst = p.get("instanceCount", 0)  # 实例条数
    d = p.get("data") or {}  # 投影数据
    sample_labels: list[str] = []  # 节点/行样本
    for n in (d.get("nodes") or d.get("entities") or [])[:6]:  # 取真实节点
        sample_labels.append(str(n.get("label") or ""))  # 名称
    if not sample_labels and d.get("rows"):  # 表格类视图
        for r in d["rows"][:6]:  # 取真实行
            sample_labels.append(str(r.get("label") or r.get("名称") or r.get("row") or ""))  # 名称
    sample_labels = [x for x in sample_labels if x]  # 去空
    facts = [  # 事实条目
        {"label": "视图定义", "rawQuote": f"{code} {p.get('nameZh') or ''}：{p.get('definition') or ''}",  # 定义原文
         "doc": p.get("nameZh")},  # 出处
        {"label": "真实投影", "rawQuote": f"{code} 投影实例 {inst} 条，真实关系 {rels} 条，数据来源真实库",  # 真实计数
         "doc": p.get("nameZh")},  # 出处
    ]  # 事实列表
    if sample_labels:  # 有真实样本
        facts.append({"label": "样本要素", "rawQuote": f"{code} 样本要素：{'、'.join(sample_labels)}",  # 样本
                      "doc": p.get("nameZh")})  # 出处
    if p.get("emptyReason"):  # 空态原因
        facts.append({"label": "空态说明", "rawQuote": p["emptyReason"], "doc": p.get("nameZh")})  # 原因
    summary = f"{code} {p.get('nameZh') or ''}：投影实例 {inst} 条，真实关系 {rels} 条"  # 摘要
    return {"type": "view", "title": f"视图 {code}", "items": facts, "total": len(facts),  # 返回
            "citations": [_cite("view", code, p.get("nameZh") or code, f"/views?code={code}")], "text": summary}  # 引用


def _find_instance_ids(db: Session, q: str, mc: int, limit: int = 6) -> list[dict]:  # 按标签定位实例
    """用真实标签/英文名/本体标签定位实例，供关系三元组查询。"""
    rows = db.execute(text(  # 多字段匹配实例
        "SELECT i.id, i.label, i.label_en, ond.label_zh AS node_label "  # 实例字段
        "FROM instance i LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id "  # 关联本体
        "WHERE i.deleted_at IS NULL AND i.classification<=:mc "  # 权限与软删
        "AND (LOWER(i.label)=LOWER(:q) OR LOWER(COALESCE(i.label_en,''))=LOWER(:q) "  # 精确匹配
        "     OR LOWER(i.label) LIKE :lk OR LOWER(COALESCE(i.label_en,'')) LIKE :lk "  # 模糊匹配
        "     OR LOWER(COALESCE(ond.label_zh,'')) LIKE :lk) "  # 本体标签匹配
        "ORDER BY (LOWER(i.label)=LOWER(:q)) DESC, i.id LIMIT :lim"  # 精确优先
    ), {"q": q, "lk": f"%{q}%", "mc": mc, "lim": limit}).mappings().all()  # 执行查询
    return [dict(r) for r in rows]  # 返回实例列表


def query_relation_facts(db: Session, q: str, mc: int, context: dict | None = None) -> dict:  # 真实关系三元组
    """按名称或编号定位实例，返回其真实关系三元组与证据出处。"""
    ctx = context or {}  # 上下文
    iid = ctx.get("instanceId")  # 上下文实例编号
    needle = (q or "").strip()  # 检索词
    m = re.search(r"(?:i|o|task|term)[:/](\d+)", needle, re.IGNORECASE) or re.search(r"\b(\d{1,6})\b", needle)  # 编号解析
    if not iid and m:  # 未从上下文取到则按编号
        iid = int(m.group(1))  # 实例编号
    seeds = []  # 种子实例
    if iid:  # 按编号查询
        row = db.execute(text("SELECT id,label,label_en FROM instance WHERE id=:i AND deleted_at IS NULL AND classification<=:mc"),
                         {"i": int(iid), "mc": mc}).mappings().first()  # 单行
        if row:  # 命中
            seeds.append(dict(row))  # 记录
    if not seeds and needle:  # 按名称定位
        seeds = _find_instance_ids(db, needle, mc, limit=3)  # 取最佳匹配
    if not seeds:  # 未定位到实例
        return {"type": "link", "title": "链路关系", "items": [], "total": 0, "citations": [],  # 空结果
                "text": f"未在当前知识库中定位到「{needle or iid}」对应的实例，无法给出真实关系"}  # 明确拒答
    facts = []  # 关系事实
    cites = []  # 引用
    seen_triples: set[tuple] = set()  # 按名称三元组去重，避免同一名称多实例重复刷屏
    for seed in seeds[:2]:  # 最多两个起点
        sid = int(seed["id"])  # 起点编号
        rows = db.execute(text(  # 查询真实关系三元组
            "SELECT r.relation_code, r.source_ref, r.confidence, "  # 关系字段
            "s.label AS source_label, t.label AS target_label, "  # 端点名称
            "CASE WHEN r.source_id=:s THEN t.id ELSE s.id END AS other_id "  # 对端编号
            "FROM instance_relation r "  # 关系表
            "JOIN instance s ON s.id=r.source_id JOIN instance t ON t.id=r.target_id "  # 两端实例
            "WHERE (r.source_id=:s OR r.target_id=:s) AND s.classification<=:mc AND t.classification<=:mc "  # 权限
            "ORDER BY (r.relation_code='CO_OCCUR') DESC, r.id LIMIT 12"  # 共现优先
        ), {"s": sid, "mc": mc}).mappings().all()  # 执行查询
        for r in rows:  # 逐条转换
            src = r["source_label"] or f"实例{r['source_id']}" if "source_id" in r.keys() else r["source_label"]  # 源名称
            a, b = r["source_label"], r["target_label"]  # 端点名称
            triple = (a, r["relation_code"], b)  # 名称级三元组
            if triple in seen_triples:  # 已展示过同名称同关系
                continue  # 跳过重复
            seen_triples.add(triple)  # 记录已展示
            fact_text = f"{a} —{r['relation_code']}→ {b}（依据：{r['source_ref']}）"  # 真实三元组
            facts.append({"label": r["relation_code"], "rawQuote": fact_text,  # 事实
                          "text": fact_text, "doc": r["source_ref"]})  # 出处
            cites.append(_cite("instance", r["other_id"], b or a, f"/instances?id={r['other_id']}"))  # 引用
    summary = f"「{seeds[0]['label']}」的真实关系：\n" + "\n".join(f["rawQuote"] for f in facts[:5]) if facts else f"「{seeds[0]['label']}」暂无可追溯关系"  # 摘要
    return {"type": "link", "title": "链路关系", "items": facts, "total": len(facts),  # 返回
            "citations": cites[:6], "text": summary}  # 引用


def search_instances(db: Session, q: str, mc: int, context: dict | None = None,  # 多字段实例检索
                     limit: int = 8) -> dict:  # 上限
    """按标签/英文名/定义/本体标签检索实例，支持从问题识别文档与视图范围。"""
    ctx = context or {}  # 上下文
    doc_no = find_doc_no(q or "")  # 文号
    view_code = find_view_code(q or "", db)  # 视图码（对齐库中大小写）
    where = ["i.deleted_at IS NULL", "i.classification<=:mc"]  # 基础过滤
    params: dict = {"mc": mc, "q": q or "", "lk": f"%{q or ''}%", "lim": limit}  # 参数
    joins = ["LEFT JOIN ontology_node ond ON ond.id=i.ontology_node_id",  # 本体锚点
             "LEFT JOIN document_version dv ON dv.id=i.version_id",  # 版本
             "LEFT JOIN document d ON d.id=dv.document_id"]  # 文档
    if doc_no:  # 指定文档范围
        where.append("UPPER(d.doc_no)=:dn"); params["dn"] = doc_no  # 文号过滤
    if view_code:  # 指定视图范围
        joins.append("JOIN instance_view iv ON iv.instance_id=i.id")  # 视图归属
        where.append("iv.view_code=:vc"); params["vc"] = view_code  # 视图过滤
    if ctx.get("viewCode") and not view_code:  # 上下文视图
        joins.append("JOIN instance_view iv ON iv.instance_id=i.id")  # 视图归属
        where.append("iv.view_code=:cvc"); params["cvc"] = ctx["viewCode"]  # 视图过滤
    if q and q.strip():  # 有检索词时多字段匹配
        where.append("(i.label LIKE :lk OR LOWER(COALESCE(i.label_en,'')) LIKE :lk "  # 标签与英文名
                     "OR LOWER(COALESCE(i.definition,'')) LIKE :lk "  # 定义
                     "OR LOWER(COALESCE(ond.label_zh,'')) LIKE :lk "  # 本体中文标签
                     "OR LOWER(COALESCE(ond.label_en,'')) LIKE :lk)")  # 本体英文标签
    base = "FROM instance i " + " ".join(dict.fromkeys(joins)) + " WHERE " + " AND ".join(where)  # 组装
    total = db.execute(text(f"SELECT COUNT(DISTINCT i.id) {base}"), params).scalar_one()  # 总数
    rows = db.execute(text(  # 精确匹配优先
        f"SELECT DISTINCT i.id, i.label, i.label_en, i.definition, i.layer, "  # 实例字段
        f"i.lifecycle_state, i.confidence, d.doc_no, d.title AS doc_title, "  # 状态与文档
        f"ond.label_zh AS node_label, ond.data_group AS node_group, "  # 本体信息
        f"(SELECT e.quote FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "  # 证据原文
        f" WHERE ie.instance_id=i.id ORDER BY e.id LIMIT 1) AS raw_quote "  # 取首条证据
        f" {base} ORDER BY (LOWER(i.label)=LOWER(:q)) DESC, i.id LIMIT :lim"  # 排序与截断
    ), params).mappings().all()  # 执行查询
    items = []  # 事实条目
    for r in rows:  # 逐条转换
        d = dict(r)  # 字典化
        items.append({"id": d["id"], "label": d["label"], "layer": d["layer"],  # 基础字段
                      "lifecycle": d["lifecycle_state"], "confidence": d["confidence"],  # 状态
                      "doc": d.get("doc_no") or d.get("doc_title"),  # 出处文号
                      "rawQuote": d.get("raw_quote") or d.get("definition") or f"{d['label']}（{d.get('node_label') or d.get('layer') or '知识实例'}）",  # 逐字证据
                      "text": f"{d['label']}（{d.get('node_label') or d.get('layer') or '知识实例'}，{d.get('doc_no') or '未标注文号'}）"})  # 摘要
    cites = [_cite("instance", it["id"], it["label"], f"/instances?id={it['id']}") for it in items[:5]]  # 引用
    scope = f"「{doc_no}」" if doc_no else (f"「{view_code}」" if view_code else "")  # 范围说明
    summary = f"{scope}匹配「{q}」的知识实例共 {total} 条" if q else f"{scope}知识实例共 {total} 条"  # 摘要
    if items:  # 有样本
        summary += "：" + "；".join(str(it["label"]) for it in items[:5])  # 样本列表
    return {"type": "instance", "title": "知识实例", "items": items, "total": total,  # 返回
            "citations": cites, "text": summary}  # 引用

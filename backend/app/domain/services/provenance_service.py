"""多维数据来源（provenance）聚合服务。

把任一「知识对象」（知识实例 / 本体节点 / 术语 / 领域任务）的来源，
按多个维度汇总成统一结构，供前端复用渲染。来源可多维：一份数据可同时
来自文档、版本、段落、证据、抽取通道、模型、人工修订等多个维度。

返回结构：
{
  "target": {"kind": "instance", "id": 1, "label": "..."},
  "sources": [
    {"dim": "文档", "kind": "document", "ref": "ATP 3-21.21", "label": "文档标题", "detail": "文号 · 密级", "extra": {...}},
    ...
  ]
}
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力


def _clean(v): # 调用 _clean：执行对应业务步骤
    """把 None / 字符串 'null' / 空串统一视为无值。"""
    if v is None:  # 条件判定：v is None:，命中后进入对应处理分支
        return "" # 返回当前计算或渲染结果
    s = str(v).strip() # 调用 strip：执行对应业务步骤
    return "" if s.lower() in ("null", "none", "undefined", "") else s # 调用 in：执行对应业务步骤


def _parts(*values) -> str: # 调用 _parts：执行对应业务步骤
    return " · ".join(x for x in (_clean(v) for v in values) if x) # 调用 _clean：执行对应业务步骤


def _nz(v, dash: str = "—"): # 调用 _nz：执行对应业务步骤
    """数值展示：None 显示占位符，但 0 是有效值必须保留。"""
    return dash if v is None else str(v) # 调用 str：转换为字符串


# 统一的九维来源契约：文档 / 版本 / 段落 / 证据 / 抽取通道 / 置信度 /
# 人工修订 / 本体锚点 / 术语对齐。每类知识对象都返回全部维度的有无状态，
# 无值时显式标注，避免静默缺失（用户强调的"所有本体和数据均标注数据来源，可多维"）。
STANDARD_DIMENSIONS = [
    "来源文档", "文档版本", "段落定位", "证据锚点", "抽取通道", # 按业务契约完成当前步骤处理
    "置信度", "人工修订", "本体锚点", "术语对齐", # 按业务契约完成当前步骤处理
]

# 各类知识对象历史使用的维度名 → 标准维度别名，保证覆盖统计语义一致
_DIM_ALIAS = {
    "来源引用": "来源文档", # 映射 来源引用 → 来源文档，用于筛选与中文展示
    "对齐命中": "术语对齐", # 映射 对齐命中 → 术语对齐，用于筛选与中文展示
    "本体归属": "本体锚点", # 映射 本体归属 → 本体锚点，用于筛选与中文展示
    "来源术语": "术语对齐", # 映射 来源术语 → 术语对齐，用于筛选与中文展示
}


def _dimension_coverage(sources: list[dict]) -> list[dict]: # 调用 _dimension_coverage：执行对应业务步骤
    """按标准维度汇总覆盖状态，供前端显式展示"有/无"。"""
    present = set() # 调用 set：设定字段值
    for s in sources:  # 遍历处理：s in sources:，逐项执行下方逻辑
        d = s["dim"] # 设定 d：保存当前步骤处理结果
        present.add(_DIM_ALIAS.get(d, d)) # 调用 get：按键读取字段值
    return [{"dim": d, "present": d in present} for d in STANDARD_DIMENSIONS] # 返回当前计算或渲染结果


def _src(dim: str, kind: str, ref: str, label: str, detail: str = "", extra: dict | None = None) -> dict:  # 定义 _src：中文字段标签映射
    # extra 内同样剔除占位值，避免前端展开看到 "null"
    extra = {k: v for k, v in (extra or {}).items() if _clean(v) or v in (0, False)}
    return {"dim": dim, "kind": kind, "ref": _clean(ref), "label": _clean(label),  # 返回中文字段标签映射，作为本步骤输出
            "detail": _clean(detail), "extra": extra} # 映射 detail → _clean(detail), "extra": extra，用于筛选与中文展示


def instance_sources(db: Session, iid: int, max_clearance: int) -> dict:  # 定义 instance_sources：最高密级权限
    """知识实例的多维来源。"""
    inst = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT i.*, d.title AS doc_title, d.doc_no, d.classification AS doc_cls, "  # 处理密级、标题
        "dv.version_no, dv.version_type, dv.language AS ver_lang, " # 按业务契约完成当前步骤处理
        "er.job_id, er.provider, er.source_channel AS er_channel, er.confidence AS er_conf, "  # 处理抽取通道、置信度
        "ej.created_at AS job_created, ej.status AS job_status "  # 处理创建时间、状态
        "FROM instance i "  # 处理知识实例
        "LEFT JOIN document_version dv ON dv.id=i.version_id "  # 设定 文档版本表：版本归属
        "LEFT JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
        "LEFT JOIN extraction_result er ON er.id=i.result_id "  # 设定 抽取候选结果表：抽取候选结果表
        "LEFT JOIN extraction_job ej ON ej.id=er.job_id "  # 设定 抽取任务表：抽取任务表
        "WHERE i.id=:i AND i.deleted_at IS NULL"  # 设定 "WHERE i.id：软删除时间
    ), {"i": iid}).mappings().first() # 调用 first：执行对应业务步骤
    if not inst:  # 条件判定：not inst:，命中后进入对应处理分支
        raise NotFoundError("实例不存在")  # 抛出异常：NotFoundError("实例不存在")，中止当前流程并向上层传播
    if (inst.get("classification") or 0) > max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise NotFoundError("实例不存在")  # 抛出异常：NotFoundError("实例不存在")，中止当前流程并向上层传播

    sources: list[dict] = [] # 接口入参 sources，由调用方按契约传入
    #文档 + 版本维度
    if inst.get("doc_title"):
        sources.append(_src( # 调用 _src：执行对应业务步骤
            "来源文档", "document", str(inst.get("doc_no") or inst["doc_title"]),  # 处理浏览器文档对象
            inst["doc_title"], # 按业务契约完成当前步骤处理
            _parts(inst.get("doc_no"), f"密级 {inst.get('doc_cls')}"), # 调用 get：按键读取字段值
            {"documentTitle": inst["doc_title"], "docNo": inst.get("doc_no")}, # 调用 get：按键读取字段值
        ))
    if inst.get("version_no") is not None:  # 条件判定：inst.get("version_no") is not None:，命中后进入对应处理分支
        sources.append(_src( # 调用 _src：执行对应业务步骤
            "文档版本", "version", f"v{inst['version_no']}",  # 处理版本
            f"第 {inst['version_no']} 版", # 按业务契约完成当前步骤处理
            _parts(inst.get("version_type"), inst.get("ver_lang")), # 调用 get：按键读取字段值
            {"versionNo": inst["version_no"], "versionType": inst.get("version_type")}, # 调用 get：按键读取字段值
        ))
    #抽取通道 + 模型 + 置信度
    channel = inst.get("source_channel") or inst.get("er_channel") or ""
    if channel:  # 条件判定：channel:，命中后进入对应处理分支
        sources.append(_src( # 调用 _src：执行对应业务步骤
            "抽取通道", "channel", channel, # 按业务契约完成当前步骤处理
            {"inherited": "继承", "manual": "人工录入", "llm": "大模型抽取"}.get(channel, channel),  # 处理大模型通道
            f"置信度 {inst['confidence']:.0%}" if inst.get("confidence") is not None else "",  # 处理置信度
            {"channel": channel, "confidence": inst.get("confidence")},  # 处理置信度
        ))
    if inst.get("provider"):  # 条件判定：inst.get("provider"):，命中后进入对应处理分支
        sources.append(_src( # 调用 _src：执行对应业务步骤
            "抽取模型", "provider", inst["provider"], inst["provider"], # 按业务契约完成当前步骤处理
            f"抽取作业 #{inst['job_id']} · {inst.get('job_status') or ''}".strip(" ·"), # 调用 strip：执行对应业务步骤
            {"provider": inst["provider"], "jobId": inst.get("job_id")},  # 处理任务标识
        ))
    #置信度维度（单列，便于统一契约展示）
    if inst.get("confidence") is not None:
        sources.append(_src( # 调用 _src：执行对应业务步骤
            "置信度", "confidence", f"{inst['confidence']:.0%}",  # 处理置信度
            f"抽取置信度 {inst['confidence']:.0%}",  # 处理置信度
            _parts(f"阈值判定", f"作业 #{inst['job_id']}" if inst.get("job_id") else None), # 调用 get：按键读取字段值
            {"confidence": inst["confidence"], "jobId": inst.get("job_id")},  # 处理置信度、任务标识
        ))
    #证据维度（可多条：段落 / 页码 / 引文）
    ev_rows = db.execute(text(
        "SELECT e.id, e.paragraph_id, e.page_no, e.char_start, e.char_end, e.quote, e.source_hash, "  # 处理字符起始偏移、字符结束偏移
        "p.text AS para_text, dv.version_no, d.title AS doc_title "  # 处理标题
        "FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "  # 设定 证据锚点：证据锚点
        "LEFT JOIN paragraph p ON p.id=e.paragraph_id " # 传入或设定 对应字段：按业务契约赋值
        "LEFT JOIN document_version dv ON dv.id=p.version_id "  # 设定 文档版本表：版本归属
        "LEFT JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
        "WHERE ie.instance_id=:i ORDER BY e.page_no, e.char_start" # 传入或设定 对应字段：字符起始偏移
    ), {"i": iid}).mappings().all() # 调用 all：执行对应业务步骤
    for e in ev_rows:  # 遍历处理：e in ev_rows:，逐项执行下方逻辑
        sources.append(_src( # 调用 _src：执行对应业务步骤
            "证据锚点", "evidence", f"证据 #{e['id']}",  # 处理证据锚点
            f"P{_nz(e.get('page_no'))} · 字符 {_nz(e.get('char_start'))}–{_nz(e.get('char_end'))}",  # 处理字符起始偏移、字符结束偏移
            (e.get("quote") or "")[:120], # 调用 get：按键读取字段值
            {"evidenceId": e["id"], "pageNo": e.get("page_no"), # 调用 get：按键读取字段值
             "quote": e.get("quote"), "sourceHash": e.get("source_hash"), # 映射 quote → e.get("quote"), "sourceHash": e.get("source_hash")，用于筛选与中文展示
             "documentTitle": e.get("doc_title")}, # 映射 documentTitle → e.get("doc_title")}，用于筛选与中文展示
        ))
    #段落定位维度（证据锚点所指向的段落）
    para_seen = set()
    for e in ev_rows:  # 遍历处理：e in ev_rows:，逐项执行下方逻辑
        pid = e.get("paragraph_id") # 调用 get：按键读取字段值
        if pid and pid not in para_seen:  # 条件判定：pid and pid not in para_seen:，命中后进入对应处理分支
            para_seen.add(pid) # 调用 add：执行对应业务步骤
            para = db.execute(text( # 调用 text：执行对应业务步骤
                "SELECT p.id, p.page_no, p.version_id, substr(p.text,1,120) AS snippet "  # 处理版本归属
                "FROM paragraph p WHERE p.id=:p" # 传入或设定 对应字段：按业务契约赋值
            ), {"p": pid}).mappings().first() # 调用 first：执行对应业务步骤
            if para:  # 条件判定：para:，命中后进入对应处理分支
                sources.append(_src( # 调用 _src：执行对应业务步骤
                    "段落定位", "paragraph", f"段落 #{pid}", # 按业务契约完成当前步骤处理
                    f"P{_nz(para.get('page_no'))}" + (f" · 版本#{para['version_id']}" if para.get('version_id') is not None else ""),  # 处理版本归属
                    (para.get("snippet") or "")[:120], # 调用 get：按键读取字段值
                    {"paragraphId": pid, "pageNo": para.get("page_no"), "versionId": para.get("version_id")},  # 处理版本归属、版本标识
                ))
    #术语对齐维度（实例证据所指向段落上的术语对齐决策）
    if para_seen:
        placeholders = ",".join(f":p{i}" for i in range(len(para_seen))) # 调用 len：获取集合长度
        aligns = db.execute(text( # 调用 text：执行对应业务步骤
            f"SELECT c.id, c.surface, c.match_type, c.confidence, c.decision, c.para_id "  # 处理置信度
            f"FROM term_alignment_candidate c " # 按业务契约完成当前步骤处理
            f"WHERE c.para_id IN ({placeholders}) AND c.decision!='pending' " # 调用 IN：执行对应业务步骤
            f"ORDER BY c.created_at DESC LIMIT 10"  # 处理创建时间
        ), {f"p{i}": pid for i, pid in enumerate(para_seen)}).mappings().all() # 调用 all：执行对应业务步骤
        for c in aligns:  # 遍历处理：c in aligns:，逐项执行下方逻辑
            sources.append(_src( # 调用 _src：执行对应业务步骤
                "术语对齐", "alignment", f"对齐 #{c['id']}",  # 处理术语对齐
                c.get("surface") or "", _parts(c.get("match_type"), c.get("decision")), # 调用 get：按键读取字段值
                {"candidateId": c["id"], "surface": c.get("surface"), # 调用 get：按键读取字段值
                 "decision": c.get("decision"), "confidence": c.get("confidence"),  # 处理置信度
                 "paragraphId": c.get("para_id")}, # 映射 paragraphId → c.get("para_id")}，用于筛选与中文展示
            ))
    #本体锚点
    if inst.get("ontology_node_id"):
        on = db.execute(text( # 调用 text：执行对应业务步骤
            "SELECT label_zh, label_en, layer, source_ref FROM ontology_node WHERE id=:n"  # 设定 本体节点表、中文标签：本体节点表、中文标签
        ), {"n": inst["ontology_node_id"]}).mappings().first()  # 执行调用：本体节点锚点
        if on:  # 条件判定：on:，命中后进入对应处理分支
            sources.append(_src( # 调用 _src：执行对应业务步骤
                "本体锚点", "ontology", f"L{on.get('layer') or '—'} #{inst['ontology_node_id']}",  # 处理本体节点锚点、本体层级
                on.get("label_zh") or on.get("label_en") or "本体节点",  # 处理中文标签、英文标签
                _parts(on.get("label_en"), on.get("source_ref")),  # 处理英文标签
                {"ontologyNodeId": inst["ontology_node_id"], "sourceRef": on.get("source_ref")},  # 处理本体节点锚点、来源引用
            ))
    #人工修订审计
    audits = db.execute(text(
        "SELECT actor_name, action, created_at FROM audit_log "  # 记录审计：创建时间、审计日志表、动作要素
        "WHERE resource_type='instance' AND resource_id=:r ORDER BY created_at DESC LIMIT 5" # 传入或设定 对应字段：创建时间、知识实例
    ), {"r": str(iid)}).mappings().all() # 调用 all：执行对应业务步骤
    for a in audits:  # 遍历处理：a in audits:，逐项执行下方逻辑
        sources.append(_src( # 调用 _src：执行对应业务步骤
            "人工修订", "audit", a.get("action") or "修订",  # 记录审计：动作要素、审计
            f"{a.get('actor_name') or '系统'} · {a.get('created_at') or ''}",  # 处理创建时间
            "", {"actor": a.get("actor_name"), "action": a.get("action"), "at": a.get("created_at")},  # 处理创建时间、动作要素、操作主体
        ))

    return { # 返回当前计算或渲染结果
        "target": {"kind": "instance", "id": iid, "label": inst.get("label")},  # 处理知识实例、中文字段标签映射
        "sources": sources, # 映射 sources → sources，用于筛选与中文展示
        "dimensions": _dimension_coverage(sources), # 映射 dimensions → _dimension_coverage(sources)，用于筛选与中文展示
    }


def ontology_sources(db: Session, nid: int, max_clearance: int) -> dict:  # 定义 ontology_sources：最高密级权限
    """本体节点的多维来源。"""
    node = db.execute(text(  # 设定 节点：节点
        "SELECT n.*, (SELECT COUNT(*) FROM term_ontology_link l WHERE l.ontology_node_id=n.id) AS term_count "  # 设定 术语与本体节点关联表、本体节点锚点：术语与本体节点关联表、本体节点锚点
        "FROM ontology_node n WHERE n.id=:n"  # 设定 本体节点表：本体节点表
    ), {"n": nid}).mappings().first() # 调用 first：执行对应业务步骤
    if not node:  # 条件判定：节点，命中后进入对应处理分支
        raise NotFoundError("本体节点不存在")  # 抛出异常：NotFoundError("本体节点不存在")，中止当前流程并向上层传播
    sources: list[dict] = [] # 接口入参 sources，由调用方按契约传入
    if node.get("source_ref"):  # 条件判定：节点，命中后进入对应处理分支
        sources.append(_src("来源引用", "source_ref", str(node["source_ref"]),  # 处理节点
                            str(node["source_ref"]), "本体定义出处",  # 处理节点
                            {"sourceRef": node["source_ref"]}))  # 处理来源引用、节点
    sources.append(_src("本体层级", "ontology", f"L{node.get('layer') or '—'}",  # 处理本体层级、节点
                        node.get("label_zh") or node.get("label_en") or "本体节点",  # 处理中文标签、英文标签、节点
                        _parts(node.get("label_en"), node.get("data_group"),  # 处理DM2 数据组、英文标签、节点
                               "冻结" if node.get("frozen") else None),  # 处理冻结不可编辑、节点
                        {"layer": node.get("layer"), "dataGroup": node.get("data_group"),  # 处理DM2 数据组、本体层级、节点
                         "frozen": bool(node.get("frozen"))}))  # 执行调用：冻结不可编辑、节点
    # realization 来源术语（可多条）
    terms = db.execute(text(
        "SELECT t.id, t.canonical, t.source, t.domain FROM term_ontology_link l "  # 处理术语与本体节点关联表、领域来源
        "JOIN term t ON t.id=l.term_id WHERE l.ontology_node_id=:n AND t.deleted_at IS NULL"  # 设定 运行术语库：本体节点锚点、软删除时间
    ), {"n": nid}).mappings().all() # 调用 all：执行对应业务步骤
    term_ids = [t["id"] for t in terms] # 设定 term_ids：保存当前步骤处理结果
    for t in terms:  # 遍历处理：t in terms:，逐项执行下方逻辑
        sources.append(_src("来源术语", "term", f"术语 #{t['id']}",  # 处理运行术语库
                            t.get("canonical") or "", _parts(t.get("source"), t.get("domain")),  # 处理领域来源
                            {"termId": t["id"], "source": t.get("source")})) # 调用 get：按键读取字段值
    #通过来源术语的对齐候选回溯到文档/版本/段落/抽取通道/置信度
    if term_ids:
        ph = ",".join(f":t{i}" for i in range(len(term_ids))) # 调用 len：获取集合长度
        chain = db.execute(text( # 调用 text：执行对应业务步骤
            f"SELECT c.id, c.surface, c.match_type, c.confidence, c.decision, "  # 处理置信度
            f"p.page_no, p.id AS para_id, dv.version_no, d.title AS doc_title, d.doc_no "  # 处理标题
            f"FROM term_alignment_candidate c " # 按业务契约完成当前步骤处理
            f"LEFT JOIN paragraph p ON p.id=c.para_id " # 传入或设定 对应字段：按业务契约赋值
            f"LEFT JOIN document_version dv ON dv.id=c.version_id "  # 设定 文档版本表：版本归属
            f"LEFT JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
            f"WHERE c.target_term_id IN ({ph}) ORDER BY c.created_at DESC LIMIT 20"  # 处理创建时间
        ), {f"t{i}": tid for i, tid in enumerate(term_ids)}).mappings().all() # 调用 all：执行对应业务步骤
        doc_seen, ver_seen, para_seen2 = set(), set(), set() # 调用 set：设定字段值
        for c in chain:  # 遍历处理：c in chain:，逐项执行下方逻辑
            if c.get("doc_title") and c["doc_title"] not in doc_seen:  # 条件判定：c.get("doc_title") and c["doc_title"] not in ，命中后进入对应处理分支
                doc_seen.add(c["doc_title"]) # 调用 add：执行对应业务步骤
                sources.append(_src("来源文档", "document", c.get("doc_no") or c["doc_title"],  # 处理浏览器文档对象
                                    c["doc_title"], "经来源术语对齐回溯", # 按业务契约完成当前步骤处理
                                    {"documentTitle": c["doc_title"], "docNo": c.get("doc_no")})) # 调用 get：按键读取字段值
            if c.get("version_no") is not None and c["version_no"] not in ver_seen:  # 条件判定：c.get("version_no") is not None and c["versio，命中后进入对应处理分支
                ver_seen.add(c["version_no"]) # 调用 add：执行对应业务步骤
                sources.append(_src("文档版本", "version", f"v{c['version_no']}",  # 处理版本
                                    f"第 {c['version_no']} 版", "", {"versionNo": c["version_no"]})) # 按业务契约完成当前步骤处理
            if c.get("para_id") and c["para_id"] not in para_seen2:  # 条件判定：c.get("para_id") and c["para_id"] not in para，命中后进入对应处理分支
                para_seen2.add(c["para_id"]) # 调用 add：执行对应业务步骤
                sources.append(_src("段落定位", "paragraph", f"段落 #{c['para_id']}", # 调用 _src：执行对应业务步骤
                                    f"P{_nz(c.get('page_no'))}", "", # 调用 get：按键读取字段值
                                    {"paragraphId": c["para_id"], "pageNo": c.get("page_no")})) # 调用 get：按键读取字段值
            if c.get("confidence") is not None:  # 条件判定：置信度，命中后进入对应处理分支
                sources.append(_src("置信度", "confidence", f"{c['confidence']:.0%}",  # 处理置信度
                                    f"对齐置信度 {c['confidence']:.0%}",  # 处理置信度
                                    _parts(c.get("surface"), c.get("decision")), # 调用 get：按键读取字段值
                                    {"confidence": c["confidence"], "surface": c.get("surface")}))  # 执行调用：置信度
            if c.get("decision") and c["decision"] != "pending":  # 条件判定：c.get("decision") and c["decision"] != "pendi，命中后进入对应处理分支
                sources.append(_src("术语对齐", "alignment", c.get("surface") or f"对齐 #{c['id']}",  # 处理术语对齐
                                    c.get("surface") or "", _parts(c.get("match_type"), c.get("decision")), # 调用 get：按键读取字段值
                                    {"candidateId": c["id"], "decision": c.get("decision")})) # 调用 get：按键读取字段值
    #人工修订审计（本体自身 + 来源术语）
    audit_ids = [str(nid)] + [str(t) for t in term_ids]
    aph = ",".join(f":a{i}" for i in range(len(audit_ids)))  # 记录审计：留痕操作主体、前后值与密级
    audits = db.execute(text(  # 记录审计：留痕操作主体、前后值与密级
        f"SELECT actor_name, action, created_at, resource_id FROM audit_log "  # 记录审计：创建时间、审计日志表、动作要素
        f"WHERE resource_type IN ('ontology','term') AND resource_id IN ({aph}) "  # 处理运行术语库
        f"ORDER BY created_at DESC LIMIT 8"  # 处理创建时间
    ), {f"a{i}": rid for i, rid in enumerate(audit_ids)}).mappings().all()  # 记录审计：留痕操作主体、前后值与密级
    for a in audits:  # 遍历处理：a in audits:，逐项执行下方逻辑
        sources.append(_src("人工修订", "audit", a.get("action") or "修订",  # 记录审计：动作要素、审计
                            f"{a.get('actor_name') or '系统'} · {a.get('created_at') or ''}", "",  # 处理创建时间
                            {"actor": a.get("actor_name"), "action": a.get("action"),  # 处理动作要素、操作主体
                             "resourceId": a.get("resource_id")})) # 映射 resourceId → a.get("resource_id")}))，用于筛选与中文展示
    return {"target": {"kind": "ontology", "id": nid, "label": node.get("label_zh") or node.get("label_en")},  # 返回中文标签、英文标签、中文字段标签映射，作为本步骤输出
            "sources": sources, # 映射 sources → sources，用于筛选与中文展示
            "dimensions": _dimension_coverage(sources)} # 映射 dimensions → _dimension_coverage(sources)，用于筛选与中文展示


def term_sources(db: Session, tid: int, max_clearance: int) -> dict:  # 定义 term_sources：最高密级权限
    """术语的多维来源。"""
    term = db.execute(text(  # 设定 运行术语库：运行术语库
        "SELECT * FROM term WHERE id=:t AND deleted_at IS NULL"  # 设定 运行术语库：软删除时间
    ), {"t": tid}).mappings().first() # 调用 first：执行对应业务步骤
    if not term:  # 条件判定：运行术语库，命中后进入对应处理分支
        raise NotFoundError("术语不存在")  # 抛出异常：NotFoundError("术语不存在")，中止当前流程并向上层传播
    sources: list[dict] = [] # 接口入参 sources，由调用方按契约传入
    source_map = {"seed": "种子术语", "user": "人工录入", "extracted": "要素抽取"}  # 设定 source_map：初始化数据
    sources.append(_src("术语来源", "term", term.get("source") or "",  # 处理运行术语库
                        source_map.get(term.get("source"), term.get("source") or ""),  # 处理运行术语库
                        _parts(term.get("domain"), term.get("language")),  # 处理领域来源、运行术语库
                        {"source": term.get("source"), "domain": term.get("domain")}))  # 执行调用：领域来源、运行术语库
    #对齐候选（原文命中 → 文档，可多条）
    cands = db.execute(text(
        "SELECT c.id, c.surface, c.match_type, c.confidence, dv.version_no, d.title AS doc_title, "  # 处理置信度、标题
        "p.page_no FROM term_alignment_candidate c " # 按业务契约完成当前步骤处理
        "LEFT JOIN document_version dv ON dv.id=c.version_id "  # 设定 文档版本表：版本归属
        "LEFT JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
        "LEFT JOIN paragraph p ON p.id=c.para_id " # 传入或设定 对应字段：按业务契约赋值
        "WHERE c.target_term_id=:t ORDER BY c.created_at DESC LIMIT 10" # 传入或设定 对应字段：创建时间
    ), {"t": tid}).mappings().all() # 调用 all：执行对应业务步骤
    for c in cands:  # 遍历处理：c in cands:，逐项执行下方逻辑
        sources.append(_src("对齐命中", "alignment", f"候选 #{c['id']}",  # 处理术语对齐
                            c.get("surface") or "", # 调用 get：按键读取字段值
                            _parts(c.get("match_type"), # 调用 get：按键读取字段值
                                   f"P{c['page_no']}" if c.get("page_no") else None, # 调用 get：按键读取字段值
                                   c.get("doc_title")), # 调用 get：按键读取字段值
                            {"candidateId": c["id"], "surface": c.get("surface"), # 调用 get：按键读取字段值
                             "matchType": c.get("match_type"), "documentTitle": c.get("doc_title")})) # 映射 matchType → c.get("match_type"), "documentTitle": c.get("doc_title")}))，用于筛选与中文展示
    #本体归属
    links = db.execute(text(
        "SELECT l.ontology_node_id, n.label_zh, n.layer FROM term_ontology_link l "  # 处理术语与本体节点关联表、本体节点锚点、中文标签、本体层级
        "JOIN ontology_node n ON n.id=l.ontology_node_id WHERE l.term_id=:t"  # 设定 本体节点表：本体节点锚点
    ), {"t": tid}).mappings().all() # 调用 all：执行对应业务步骤
    for l in links:  # 遍历处理：l in links:，逐项执行下方逻辑
        sources.append(_src("本体归属", "ontology", f"L{l.get('layer') or '—'} #{l['ontology_node_id']}",  # 处理本体节点锚点、本体层级
                            l.get("label_zh") or "本体节点", "",  # 处理中文标签
                            {"ontologyNodeId": l["ontology_node_id"]}))  # 处理本体节点锚点
    #人工修订审计（术语确认/修订/发布链路）
    audits = db.execute(text(
        "SELECT actor_name, action, created_at FROM audit_log "  # 记录审计：创建时间、审计日志表、动作要素
        "WHERE resource_type='term' AND resource_id=:r ORDER BY created_at DESC LIMIT 8" # 传入或设定 对应字段：创建时间、运行术语库
    ), {"r": str(tid)}).mappings().all() # 调用 all：执行对应业务步骤
    for a in audits:  # 遍历处理：a in audits:，逐项执行下方逻辑
        sources.append(_src("人工修订", "audit", a.get("action") or "修订",  # 记录审计：动作要素、审计
                            f"{a.get('actor_name') or '系统'} · {a.get('created_at') or ''}", "",  # 处理创建时间
                            {"actor": a.get("actor_name"), "action": a.get("action"),  # 处理动作要素、操作主体
                             "at": a.get("created_at")}))  # 执行调用：创建时间
    return {"target": {"kind": "term", "id": tid, "label": term.get("canonical")},  # 返回中文字段标签映射、运行术语库，作为本步骤输出
            "sources": sources, # 映射 sources → sources，用于筛选与中文展示
            "dimensions": _dimension_coverage(sources)} # 映射 dimensions → _dimension_coverage(sources)，用于筛选与中文展示

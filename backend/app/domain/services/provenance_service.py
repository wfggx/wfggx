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
from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError


def _clean(v):
    """把 None / 字符串 'null' / 空串统一视为无值。"""
    if v is None:
        return ""
    s = str(v).strip()
    return "" if s.lower() in ("null", "none", "undefined", "") else s


def _parts(*values) -> str:
    return " · ".join(x for x in (_clean(v) for v in values) if x)


def _src(dim: str, kind: str, ref: str, label: str, detail: str = "", extra: dict | None = None) -> dict:
    # extra 内同样剔除占位值，避免前端展开看到 "null"
    extra = {k: v for k, v in (extra or {}).items() if _clean(v) or v in (0, False)}
    return {"dim": dim, "kind": kind, "ref": _clean(ref), "label": _clean(label),
            "detail": _clean(detail), "extra": extra}


def instance_sources(db: Session, iid: int, max_clearance: int) -> dict:
    """知识实例的多维来源。"""
    inst = db.execute(text(
        "SELECT i.*, d.title AS doc_title, d.doc_no, d.classification AS doc_cls, "
        "dv.version_no, dv.version_type, dv.language AS ver_lang, "
        "er.job_id, er.provider, er.source_channel AS er_channel, er.confidence AS er_conf, "
        "ej.created_at AS job_created, ej.status AS job_status "
        "FROM instance i "
        "LEFT JOIN document_version dv ON dv.id=i.version_id "
        "LEFT JOIN document d ON d.id=dv.document_id "
        "LEFT JOIN extraction_result er ON er.id=i.result_id "
        "LEFT JOIN extraction_job ej ON ej.id=er.job_id "
        "WHERE i.id=:i AND i.deleted_at IS NULL"
    ), {"i": iid}).mappings().first()
    if not inst:
        raise NotFoundError("实例不存在")
    if (inst.get("classification") or 0) > max_clearance:
        raise NotFoundError("实例不存在")

    sources: list[dict] = []
    #文档 + 版本维度
    if inst.get("doc_title"):
        sources.append(_src(
            "来源文档", "document", str(inst.get("doc_no") or inst["doc_title"]),
            inst["doc_title"],
            _parts(inst.get("doc_no"), f"密级 {inst.get('doc_cls')}"),
            {"documentTitle": inst["doc_title"], "docNo": inst.get("doc_no")},
        ))
    if inst.get("version_no") is not None:
        sources.append(_src(
            "文档版本", "version", f"v{inst['version_no']}",
            f"第 {inst['version_no']} 版",
            _parts(inst.get("version_type"), inst.get("ver_lang")),
            {"versionNo": inst["version_no"], "versionType": inst.get("version_type")},
        ))
    #抽取通道 + 模型 + 置信度
    channel = inst.get("source_channel") or inst.get("er_channel") or ""
    if channel:
        sources.append(_src(
            "抽取通道", "channel", channel,
            {"inherited": "继承", "manual": "人工录入", "llm": "大模型抽取"}.get(channel, channel),
            f"置信度 {inst['confidence']:.0%}" if inst.get("confidence") is not None else "",
            {"channel": channel, "confidence": inst.get("confidence")},
        ))
    if inst.get("provider"):
        sources.append(_src(
            "抽取模型", "provider", inst["provider"], inst["provider"],
            f"抽取作业 #{inst['job_id']} · {inst.get('job_status') or ''}".strip(" ·"),
            {"provider": inst["provider"], "jobId": inst.get("job_id")},
        ))
    #证据维度（可多条：段落 / 页码 / 引文）
    ev_rows = db.execute(text(
        "SELECT e.id, e.page_no, e.char_start, e.char_end, e.quote, e.source_hash, "
        "p.text AS para_text, dv.version_no, d.title AS doc_title "
        "FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "
        "LEFT JOIN paragraph p ON p.id=e.paragraph_id "
        "LEFT JOIN document_version dv ON dv.id=p.version_id "
        "LEFT JOIN document d ON d.id=dv.document_id "
        "WHERE ie.instance_id=:i ORDER BY e.page_no, e.char_start"
    ), {"i": iid}).mappings().all()
    for e in ev_rows:
        sources.append(_src(
            "证据锚点", "evidence", f"证据 #{e['id']}",
            f"P{e.get('page_no') or '—'} · 字符 {e.get('char_start') or '—'}–{e.get('char_end') or '—'}",
            (e.get("quote") or "")[:120],
            {"evidenceId": e["id"], "pageNo": e.get("page_no"),
             "quote": e.get("quote"), "sourceHash": e.get("source_hash"),
             "documentTitle": e.get("doc_title")},
        ))
    #本体锚点
    if inst.get("ontology_node_id"):
        on = db.execute(text(
            "SELECT label_zh, label_en, layer, source_ref FROM ontology_node WHERE id=:n"
        ), {"n": inst["ontology_node_id"]}).mappings().first()
        if on:
            sources.append(_src(
                "本体锚点", "ontology", f"L{on.get('layer') or '—'} #{inst['ontology_node_id']}",
                on.get("label_zh") or on.get("label_en") or "本体节点",
                _parts(on.get("label_en"), on.get("source_ref")),
                {"ontologyNodeId": inst["ontology_node_id"], "sourceRef": on.get("source_ref")},
            ))
    #人工修订审计
    audits = db.execute(text(
        "SELECT actor_name, action, created_at FROM audit_log "
        "WHERE resource_type='instance' AND resource_id=:r ORDER BY created_at DESC LIMIT 5"
    ), {"r": str(iid)}).mappings().all()
    for a in audits:
        sources.append(_src(
            "人工修订", "audit", a.get("action") or "修订",
            f"{a.get('actor_name') or '系统'} · {a.get('created_at') or ''}",
            "", {"actor": a.get("actor_name"), "action": a.get("action"), "at": a.get("created_at")},
        ))

    return {
        "target": {"kind": "instance", "id": iid, "label": inst.get("label")},
        "sources": sources,
    }


def ontology_sources(db: Session, nid: int, max_clearance: int) -> dict:
    """本体节点的多维来源。"""
    node = db.execute(text(
        "SELECT n.*, (SELECT COUNT(*) FROM term_ontology_link l WHERE l.ontology_node_id=n.id) AS term_count "
        "FROM ontology_node n WHERE n.id=:n"
    ), {"n": nid}).mappings().first()
    if not node:
        raise NotFoundError("本体节点不存在")
    sources: list[dict] = []
    if node.get("source_ref"):
        sources.append(_src("来源引用", "source_ref", str(node["source_ref"]),
                            str(node["source_ref"]), "本体定义出处",
                            {"sourceRef": node["source_ref"]}))
    sources.append(_src("本体层级", "ontology", f"L{node.get('layer') or '—'}",
                        node.get("label_zh") or node.get("label_en") or "本体节点",
                        _parts(node.get("label_en"), node.get("data_group"),
                               "冻结" if node.get("frozen") else None),
                        {"layer": node.get("layer"), "dataGroup": node.get("data_group"),
                         "frozen": bool(node.get("frozen"))}))
    # realization 来源术语（可多条）
    terms = db.execute(text(
        "SELECT t.id, t.canonical, t.source, t.domain FROM term_ontology_link l "
        "JOIN term t ON t.id=l.term_id WHERE l.ontology_node_id=:n AND t.deleted_at IS NULL"
    ), {"n": nid}).mappings().all()
    for t in terms:
        sources.append(_src("来源术语", "term", f"术语 #{t['id']}",
                            t.get("canonical") or "", _parts(t.get("source"), t.get("domain")),
                            {"termId": t["id"], "source": t.get("source")}))
    audits = db.execute(text(
        "SELECT actor_name, action, created_at FROM audit_log "
        "WHERE resource_type IN ('ontology','term') AND resource_id=:r ORDER BY created_at DESC LIMIT 5"
    ), {"r": str(nid)}).mappings().all()
    for a in audits:
        sources.append(_src("人工修订", "audit", a.get("action") or "修订",
                            f"{a.get('actor_name') or '系统'} · {a.get('created_at') or ''}", "",
                            {"actor": a.get("actor_name"), "action": a.get("action")}))
    return {"target": {"kind": "ontology", "id": nid, "label": node.get("label_zh") or node.get("label_en")},
            "sources": sources}


def term_sources(db: Session, tid: int, max_clearance: int) -> dict:
    """术语的多维来源。"""
    term = db.execute(text(
        "SELECT * FROM term WHERE id=:t AND deleted_at IS NULL"
    ), {"t": tid}).mappings().first()
    if not term:
        raise NotFoundError("术语不存在")
    sources: list[dict] = []
    source_map = {"seed": "种子术语", "user": "人工录入", "extracted": "要素抽取"}
    sources.append(_src("术语来源", "term", term.get("source") or "",
                        source_map.get(term.get("source"), term.get("source") or ""),
                        _parts(term.get("domain"), term.get("language")),
                        {"source": term.get("source"), "domain": term.get("domain")}))
    #对齐候选（原文命中 → 文档，可多条）
    cands = db.execute(text(
        "SELECT c.id, c.surface, c.match_type, c.confidence, dv.version_no, d.title AS doc_title, "
        "p.page_no FROM term_alignment_candidate c "
        "LEFT JOIN document_version dv ON dv.id=c.version_id "
        "LEFT JOIN document d ON d.id=dv.document_id "
        "LEFT JOIN paragraph p ON p.id=c.para_id "
        "WHERE c.target_term_id=:t ORDER BY c.created_at DESC LIMIT 10"
    ), {"t": tid}).mappings().all()
    for c in cands:
        sources.append(_src("对齐命中", "alignment", f"候选 #{c['id']}",
                            c.get("surface") or "",
                            _parts(c.get("match_type"),
                                   f"P{c['page_no']}" if c.get("page_no") else None,
                                   c.get("doc_title")),
                            {"candidateId": c["id"], "surface": c.get("surface"),
                             "matchType": c.get("match_type"), "documentTitle": c.get("doc_title")}))
    #本体归属
    links = db.execute(text(
        "SELECT l.ontology_node_id, n.label_zh, n.layer FROM term_ontology_link l "
        "JOIN ontology_node n ON n.id=l.ontology_node_id WHERE l.term_id=:t"
    ), {"t": tid}).mappings().all()
    for l in links:
        sources.append(_src("本体归属", "ontology", f"L{l.get('layer') or '—'} #{l['ontology_node_id']}",
                            l.get("label_zh") or "本体节点", "",
                            {"ontologyNodeId": l["ontology_node_id"]}))
    return {"target": {"kind": "term", "id": tid, "label": term.get("canonical")}, "sources": sources}

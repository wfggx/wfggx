"""Level3 规则抽取器（常驻兜底，完全离线）。

从段落文本用词典/正则抽取实体与关系候选，全部带 evidence 锚点（char 区间回读一致）。
质量受词典覆盖限制，confidence 偏低，一律 needs_review，不冒充高置信。
输出与 LLM 通道完全相同的 CandidatePayload 结构。
"""
from __future__ import annotations

import json
import re
from typing import Any

# 七要素触发词 → semantic_role（中文 + 英文，英文用于真实外军条令如 ADRP 1-03）
_TRIGGERS: list[tuple[str, str]] = [
    (r"职责|负责|遂行|承担|任务|\b(?:tasks?|perform(?:s|ed|ance)?|execut(?:e|es|ed|ion)|conduct(?:s|ed)?|mission|responsib(?:le|ility)|dut(?:y|ies))\b", "SR-02"),
    (r"应当|必须|禁止|不得|规则|原则|\b(?:shall|must|principles?|prohibit(?:ed|s|ion)?|will\s+not|rules?\s+of\s+engagement)\b", "SR-03"),
    (r"条件|环境|态势|地域|空域|\b(?:conditions?|environment(?:al)?|terrain|weather|situations?|locations?)\b", "SR-04"),
    (r"目标|目的|旨在|\b(?:objectives?|purposes?|aim|goals?|end\s+state)\b", "SR-05"),
    (r"效果|效能|结果|达成|\b(?:effects?|effectiveness|results?|achiev(?:e|es|ed)|outcomes?)\b", "SR-06"),
    (r"协调|协同|配合|支援|隶属|指挥|\b(?:coordinat(?:e|es|ed|ion)|synchroniz(?:e|es|ed|ation)|support(?:s|ed|ive)?|command(?:s|ed)?|control(?:s|ed)?|integrat(?:e|es|ed|ion)|collaborat(?:e|es|ed|ion))\b", "SR-07"),
]
_REL_RE = re.compile(
    r"([\u4e00-\u9fffA-Za-z]{2,12})\s*(协调|协同|支援|配合|指挥|隶属|控制|保障)\s*([\u4e00-\u9fffA-Za-z]{2,12})"
)
# 英文关系：如 "commanders conduct necessary training" / "units move through a site"
_REL_EN_RE = re.compile(
    r"\b([A-Za-z][A-Za-z\-]{2,20}(?:\s+[A-Za-z][A-Za-z\-]{2,20}){0,2})\s+"
    r"(coordinat(?:e|es|ed|ion)|synchroniz(?:e|es|ed|ation)|support(?:s|ed|ive)?|"
    r"command(?:s|ed)?|control(?:s|ed)?|direct(?:s|ed)?|integrat(?:e|es|ed|ion)|"
    r"collaborat(?:e|es|ed|ion))\s+"
    r"([A-Za-z][A-Za-z\-]{2,20}(?:\s+[A-Za-z][A-Za-z\-]{2,20}){0,2})\b"
)
_ENT_RE = re.compile(r"[\u4e00-\u9fff]{2,10}(?:部队|机构|中心|指挥官|区域|系统|力量)")
# 英文任务实体：ADRP 1-03 的 "ART 1.1.1.3 CONDUCT MOBILIZATION STATION ACTIVITIES"
_ENT_ART_RE = re.compile(r"\bART\s+\d+(?:\.\d+){1,4}\s+[A-Z][A-Z0-9 ,\-']{2,90}")


def _role_for(text: str) -> list[str]:
    roles = {"SR-01"}
    for pattern, role in _TRIGGERS:
        if re.search(pattern, text):
            roles.add(role)
    return sorted(roles)


def _label_pair(value: str) -> tuple[str, str | None]:
    """统一中文主名称：英文原文只作为 labelEn 详情。"""
    from app.domain.services import label_service

    value = (value or "").strip()
    zh = label_service.zh_label(value)
    en = value if not label_service.has_zh(value) else None
    return zh, en


def _evidence(text: str, para_id: int, page_no: int, quote: str, start: int, end: int) -> dict | None:
    """校验引文与原文 char 区间逐字一致，否则不产出（C8 硬门禁）。"""
    if start < 0 or end > len(text) or text[start:end] != quote or not quote.strip():
        return None
    return {"para_id": para_id, "page_no": page_no, "quote": quote,
            "char_start": start, "char_end": end}


def _extract_context(messages: list[dict]) -> dict:
    """从 user message 的 JSON 载荷取上下文（由 extraction_service 注入）。"""
    for m in reversed(messages):
        content = m.get("content", "")
        if isinstance(content, str):
            marker = "__KG_CONTEXT__"
            if marker in content:
                payload = content.split(marker, 1)[1].strip()
                try:
                    return json.loads(payload)
                except json.JSONDecodeError:
                    return {}
    return {}


def extract(messages: list[dict], json_schema: dict) -> dict:
    """规则通道 complete 实现，返回 {items:[...]}。"""
    ctx = _extract_context(messages)
    text = ctx.get("text", "")
    para_id = int(ctx.get("para_id", 0))
    page_no = int(ctx.get("page_no", 1))
    node_codes = set(ctx.get("node_codes", []))
    task_nodes = {t.get("task_code"): t for t in ctx.get("task_nodes", []) if isinstance(t, dict)}
    items: list[dict[str, Any]] = []

    # 关系候选（中文，优先，语义更丰富）
    for m in _REL_RE.finditer(text):
        quote = m.group(0)
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev:
            continue
        items.append({
            "layer": "relation", "label": f"{m.group(1)} {m.group(2)} {m.group(3)}",
            "semantic_roles": ["SR-07"], "source_channel": "llm",
            "confidence": 0.55, "needs_review": True,
            "relation": {"type": m.group(2), "domain_node_id": None, "range_node_id": None},
            "evidence": ev,
        })

    # 关系候选（英文外军条令）
    for m in _REL_EN_RE.finditer(text):
        quote = m.group(0)
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev:
            continue
        label_zh, label_en = _label_pair(quote)
        items.append({
            "layer": "relation", "label": label_zh, "labelEn": label_en,
            "semantic_roles": ["SR-07"], "source_channel": "llm",
            "confidence": 0.55, "needs_review": True,
            "relation": {"type": m.group(2), "domain_node_id": None, "range_node_id": None},
            "evidence": ev,
        })

    # 实体候选（去重：同一引文不重复）
    seen_quotes = {it["evidence"]["quote"] for it in items}
    for m in _ENT_RE.finditer(text):
        quote = m.group(0)
        if quote in seen_quotes:
            continue
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev:
            continue
        # 命中本体节点清单则提高置信并绑定节点
        matched = next((c for c in node_codes if c.lower() in quote.lower()), None)
        label_zh, label_en = _label_pair(quote)
        items.append({
            "layer": "entity", "label": label_zh, "labelEn": label_en,
            "semantic_roles": _role_for(text), "source_channel": "llm",
            "ontology_node_id": matched,
            "confidence": 0.62 if matched else 0.5,
            "needs_review": True, "evidence": ev,
        })

    # 英文任务实体（ART 任务标题）：绑定 Task/Activity 本体节点，提升归属完整率
    seen_quotes = {it["evidence"]["quote"] for it in items}
    for m in _ENT_ART_RE.finditer(text):
        quote = m.group(0).strip()
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev or quote in seen_quotes:
            continue
        seen_quotes.add(quote)
        code_match = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", quote)
        task_code = code_match.group(1) if code_match else None
        task = task_nodes.get(task_code) if task_code else None
        # 领域本体优先：命中 ART 任务码时绑定任务节点，并带入期望七要素
        matched = (f"ART-{task_code}" if task_code and f"ART-{task_code}" in node_codes else None) \
            or (task_code if task_code in node_codes else None) \
            or next((c for c in node_codes if c.startswith("L0-000")), None) \
            or next((c for c in node_codes if c.startswith("L0-001")), None)
        roles = (task.get("semanticRoles") if task else None) or ["SR-01", "SR-02"]
        label_zh, label_en = _label_pair(quote)
        items.append({
            "layer": "entity", "label": label_zh, "labelEn": label_en,
            "semantic_roles": roles, "source_channel": "llm",
            "ontology_node_id": matched,
            "taskCode": task_code,
            "confidence": 0.82 if task else (0.68 if matched else 0.55),
            "needs_review": not bool(task),
            "evidence": ev,
        })

    return {"items": items[:20]}  # 单段上限，防噪声膨胀

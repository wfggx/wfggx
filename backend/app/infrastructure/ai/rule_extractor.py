"""Level3 规则抽取器（常驻兜底，完全离线）。

以「内部标准术语集（中英双语 + 六类本体要素）+ DM2 基础本体关系契约」为锚点，
从段落文本抽取带证据锚点的实体/动作/规则/公理/函数与关系候选。

设计要点：
- 词典锚定优先：标准术语的中英主名、别名、缩写统一走 term_match.build_pattern，
  长词优先 + 区间去重，避免 "fire" 抢占 "fire support"。
- 六类要素落到 payload.elementType，并绑定 L1 标准术语节点与 DM2 数据组。
- 关系抽取依托 DM2 R01~R37 的域值契约：仅当关系词两侧的实体分别满足定义域与
  值域数据组时才产出关系候选，杜绝无约束的动词误报。
- 所有候选均带 evidence（char 区间逐字回读一致，C8 硬门禁），低置信强制 needs_review。
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from app.domain.services.term_match import build_pattern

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
_REL_EN_RE = re.compile(
    r"\b([A-Za-z][A-Za-z\-]{2,20}(?:\s+[A-Za-z][A-Za-z\-]{2,20}){0,2})\s+"
    r"(coordinat(?:e|es|ed|ion)|synchroniz(?:e|es|ed|ation)|support(?:s|ed|ive)?|"
    r"command(?:s|ed)?|control(?:s|ed)?|direct(?:s|ed)?|integrat(?:e|es|ed|ion)|"
    r"collaborat(?:e|es|ed|ion))\s+"
    r"([A-Za-z][A-Za-z\-]{2,20}(?:\s+[A-Za-z][A-Za-z\-]{2,20}){0,2})\b"
)
_ENT_RE = re.compile(r"[\u4e00-\u9fff]{2,10}(?:部队|机构|中心|指挥官|区域|系统|力量)")
_ENT_ART_RE = re.compile(r"\bART\s+\d+(?:\.\d+){1,4}\s+[A-Z][A-Z0-9 ,\-']{2,90}")
_MAX_ITEMS = 40

# 通用关系词 → DM2 关系契约码（避免裸动词被 C3 判为未声明关系类型）
_GENERIC_REL_CODE = {
    "协调": "R25", "协同": "R25", "配合": "R25", "隶属": "R10",
    "指挥": "R24", "控制": "R24", "支援": "R08", "保障": "R08",
    "coordinat": "R25", "synchroniz": "R25", "integrat": "R25",
    "collaborat": "R25", "support": "R08", "command": "R24",
    "control": "R24", "direct": "R24",
}


def _rel_code(verb: str) -> str:
    v = (verb or "").strip().lower()
    if v in _GENERIC_REL_CODE:
        return _GENERIC_REL_CODE[v]
    for prefix, code in _GENERIC_REL_CODE.items():
        if len(prefix) >= 4 and v.startswith(prefix):
            return code
    return "R29"  # hasAspect：保守兜底，仍属于 DM2 契约声明的关系


@lru_cache(maxsize=4096)
def _pattern_for(surface: str):
    return build_pattern(surface)


# 词典索引常驻缓存：由 extraction_service 在任务启动时注入，避免每段重复序列化 1 万+ 词条
_INDEX_CACHE: dict = {"surfaces": [], "relations": {}, "key": None}
_SURFACE_BUCKET: dict = {"key": None, "byToken": {}, "byChar": {}}


def configure(index: dict) -> None:
    """注入标准术语抽取索引（与领域本体同源）。"""
    _INDEX_CACHE["surfaces"] = [
        {k: v for k, v in s.items() if k != "pattern"}
        for s in (index.get("surfaces") or [])
    ]
    _INDEX_CACHE["relations"] = index.get("relations") or {}
    _INDEX_CACHE["key"] = id(_INDEX_CACHE["surfaces"])
    _SURFACE_BUCKET["key"] = None


def _candidate_surfaces(text: str, surfaces: list[dict]) -> list[dict]:
    """按首词/首字倒排预筛，避免上万条正则逐段全量扫描。"""
    key = id(surfaces)
    if _SURFACE_BUCKET["key"] != key:
        by_token: dict[str, list[dict]] = {}
        by_char: dict[str, list[dict]] = {}
        for td in surfaces:
            s = (td.get("surface") or "").strip()
            if not s:
                continue
            if re.match(r"[A-Za-z0-9]", s):
                tok = re.split(r"[\s\-/]+", s.lower())[0]
                by_token.setdefault(tok, []).append(td)
            else:
                by_char.setdefault(s[0], []).append(td)
        _SURFACE_BUCKET.update(key=key, byToken=by_token, byChar=by_char)
    text_low = text.lower()
    tokens = set(re.findall(r"[a-z0-9]+", text_low))
    out: list[dict] = []
    seen_ids: set[int] = set()
    for tok in tokens:
        for td in _SURFACE_BUCKET["byToken"].get(tok, []):
            if id(td) not in seen_ids:
                seen_ids.add(id(td))
                out.append(td)
    chars = set(re.findall(r"[\u4e00-\u9fff]", text))
    for ch in chars:
        for td in _SURFACE_BUCKET["byChar"].get(ch, []):
            if id(td) not in seen_ids:
                seen_ids.add(id(td))
                out.append(td)
    return out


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


def _standard_hits(text: str, surfaces: list[dict]) -> list[dict]:
    """标准术语词典扫描：倒排预筛 + 长词优先 + 区间去重。"""
    spans: list[dict] = []
    for td in _candidate_surfaces(text, surfaces):
        pat = _pattern_for(td["surface"])
        if not pat:
            continue
        for m in pat.finditer(text):
            spans.append({
                "start": m.start(), "end": m.end(), "quote": m.group(0),
                "term": td,
            })
    # 长词优先；同长度按置信度降序
    spans.sort(key=lambda x: (-(x["end"] - x["start"]), -float(x["term"].get("confidence") or 0)))
    accepted: list[dict] = []
    for hit in spans:
        if any(not (hit["end"] <= a["start"] or hit["start"] >= a["end"]) for a in accepted):
            continue
        accepted.append(hit)
    return sorted(accepted, key=lambda x: x["start"])


# DM2 域值与标准术语数据组的等价集合（Performer 可由组织或人员承载，资源可由能力/系统承载）
_GROUP_EQUIV: dict[str, set[str]] = {
    "Capability": {"Capability", "ResourceFlows"},
    "ResourceFlows": {"Capability", "ResourceFlows"},
    "Services": {"Services", "ResourceFlows"},
    "InformationAndData": {"InformationAndData", "Goals"},
}


def _group_ok(actual: str | None, expected: set[str]) -> bool:
    if not actual:
        return False
    if actual in expected:
        return True
    for key, equiv in _GROUP_EQUIV.items():
        if key in expected and actual in equiv:
            return True
    return False


def _dm2_relations(text: str, hits: list[dict], para_id: int,
                   page_no: int, relations: dict) -> list[dict]:
    """依托 DM2 域值契约抽取关系候选。"""
    anchors = [h for h in hits if h["term"].get("elementType") != "relation"
               and h["term"].get("dm2Group")]
    rel_hits = [h for h in hits if h["term"].get("elementType") == "relation"
                and h["term"].get("dm2RelationCode")]
    out: list[dict] = []
    seen: set[tuple[str, int, int]] = set()
    for rh in rel_hits:
        code = rh["term"]["dm2RelationCode"]
        spec = relations.get(code) or {}
        doms, ranges = set(spec.get("domainGroups") or []), set(spec.get("rangeGroups") or [])
        if not doms or not ranges:
            continue
        before = [h for h in anchors if h["end"] <= rh["start"] and rh["start"] - h["end"] <= 140
                  and _group_ok(h["term"].get("dm2Group"), doms)]
        after = [h for h in anchors if h["start"] >= rh["end"] and h["start"] - rh["end"] <= 140
                 and _group_ok(h["term"].get("dm2Group"), ranges)]
        if not before or not after:
            continue
        src, dst = before[-1], after[0]
        s_node, t_node = src["term"].get("nodeId"), dst["term"].get("nodeId")
        if not s_node or not t_node or str(s_node) == str(t_node):
            continue
        start, end = min(src["start"], dst["end"]), max(src["start"], dst["end"])
        quote = text[start:end]
        ev = _evidence(text, para_id, page_no, quote, start, end)
        key = (code, start, end)
        if not ev or key in seen:
            continue
        seen.add(key)
        out.append({
            "layer": "relation",
            "label": f"{src['term']['canonical']} {rh['term']['canonical']} {dst['term']['canonical']}",
            "labelEn": f"{src['term']['labelEn']} {spec.get('name', '')} {dst['term']['labelEn']}",
            "semantic_roles": ["SR-07"], "source_channel": "llm",
            "elementType": "relation", "dm2RelationCode": code,
            "standardTermCode": rh["term"].get("termCode"),
            "relation": {"type": code, "domain_node_id": str(s_node),
                         "range_node_id": str(t_node)},
            "confidence": 0.72, "needs_review": True, "evidence": ev,
        })
    return out


def extract(messages: list[dict], json_schema: dict) -> dict:
    """规则通道 complete 实现，返回 {items:[...]}。"""
    ctx = _extract_context(messages)
    text = ctx.get("text", "")
    para_id = int(ctx.get("para_id", 0))
    page_no = int(ctx.get("page_no", 1))
    node_codes = set(ctx.get("node_codes", []))
    task_nodes = {t.get("task_code"): t for t in ctx.get("task_nodes", []) if isinstance(t, dict)}
    surfaces = ctx.get("standardSurfaces") or _INDEX_CACHE["surfaces"]
    relations = ctx.get("dm2Relations") or _INDEX_CACHE["relations"]
    scope = ctx.get("ontologyScope") or {}
    # 严格领域本体模式：仅保留绑定 L1 本体锚点的标准术语与 DM2 域值关系候选，
    # 关闭无本体锚点的通用正则兜底，确保抽取结果 100% 来自所选领域本体。
    strict_scope = bool(scope)
    allow_art = (not strict_scope
                 or (not scope.get("elementTypes") or "task" in scope["elementTypes"]))
    if strict_scope and scope.get("domains") and "art_task" not in scope["domains"]:
        allow_art = False
    items: list[dict[str, Any]] = []

    # 1) 标准术语集锚定抽取（六类要素）
    hits = _standard_hits(text, surfaces)
    for hit in hits:
        td = hit["term"]
        quote, start, end = hit["quote"], hit["start"], hit["end"]
        ev = _evidence(text, para_id, page_no, quote, start, end)
        if not ev:
            continue
        etype = td.get("elementType") or "entity"
        # 关系类词条不单独产出悬空关系候选，仅由 _dm2_relations 按域值契约产出
        if etype == "relation":
            continue
        conf = float(td.get("confidence") or 0.8)
        # 过短通用词需人工复核，避免噪声直接入库
        generic = len(quote.strip()) <= 6 and " " not in quote.strip()
        if generic:
            conf = round(conf * 0.72, 3)
        roles = [td.get("semanticRole") or "SR-01"]
        if etype in ("action", "rule", "axiom", "function"):
            for r in _role_for(text):
                if r not in roles and len(roles) < 2:
                    roles.append(r)
        label_zh = td["canonical"]
        item: dict[str, Any] = {
            "layer": "relation" if etype == "relation" else "entity",
            "label": label_zh, "labelEn": td.get("labelEn"),
            "term": quote, "termCode": td.get("termCode"),
            "standardTermCode": td.get("termCode"),
            "elementType": etype, "dm2Group": td.get("dm2Group"),
            "dm2RelationCode": td.get("dm2RelationCode"),
            "semantic_roles": roles, "source_channel": "llm",
            "confidence": round(conf, 3), "needs_review": conf < 0.8,
            "evidence": ev,
        }
        nid = td.get("nodeId")
        if nid and str(nid) in node_codes:
            item["ontology_node_id"] = str(nid)
        items.append(item)

    # 2) DM2 关系骨架抽取
    items.extend(_dm2_relations(text, hits, para_id, page_no, relations))

    # 3) 通用正则兜底（标准术语未覆盖的中文关系/实体与 ART 任务标题）
    seen_quotes = {it["evidence"]["quote"] for it in items}
    for m in (_REL_RE.finditer(text) if not strict_scope else []):
        quote = m.group(0)
        if quote in seen_quotes:
            continue
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev:
            continue
        seen_quotes.add(quote)
        items.append({
            "layer": "relation", "label": f"{m.group(1)} {m.group(2)} {m.group(3)}",
            "semantic_roles": ["SR-07"], "source_channel": "llm",
            "confidence": 0.55, "needs_review": True,
            "relation": {"type": _rel_code(m.group(2)), "domain_node_id": None, "range_node_id": None},
            "dm2RelationCode": _rel_code(m.group(2)),
            "evidence": ev,
        })
    for m in (_REL_EN_RE.finditer(text) if not strict_scope else []):
        quote = m.group(0)
        if quote in seen_quotes:
            continue
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev:
            continue
        seen_quotes.add(quote)
        label_zh, label_en = _label_pair(quote)
        items.append({
            "layer": "relation", "label": label_zh, "labelEn": label_en,
            "semantic_roles": ["SR-07"], "source_channel": "llm",
            "confidence": 0.55, "needs_review": True,
            "relation": {"type": _rel_code(m.group(2)), "domain_node_id": None, "range_node_id": None},
            "dm2RelationCode": _rel_code(m.group(2)),
            "evidence": ev,
        })
    for m in (_ENT_RE.finditer(text) if not strict_scope else []):
        quote = m.group(0)
        if quote in seen_quotes:
            continue
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev:
            continue
        seen_quotes.add(quote)
        matched = next((c for c in node_codes if c.lower() in quote.lower()), None)
        label_zh, label_en = _label_pair(quote)
        items.append({
            "layer": "entity", "label": label_zh, "labelEn": label_en,
            "semantic_roles": _role_for(text), "source_channel": "llm",
            "ontology_node_id": matched,
            "confidence": 0.62 if matched else 0.5,
            "needs_review": True, "evidence": ev,
        })
    for m in (_ENT_ART_RE.finditer(text) if allow_art else []):
        quote = m.group(0).strip()
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end())
        if not ev or quote in seen_quotes:
            continue
        seen_quotes.add(quote)
        code_match = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", quote)
        task_code = code_match.group(1) if code_match else None
        task = task_nodes.get(task_code) if task_code else None
        matched = (f"ART-{task_code}" if task_code and f"ART-{task_code}" in node_codes else None) \
            or (task_code if task_code in node_codes else None) \
            or next((c for c in node_codes if c.startswith("L0-000")), None) \
            or next((c for c in node_codes if c.startswith("L0-001")), None)
        roles = (task.get("semanticRoles") if task else None) or ["SR-01", "SR-02"]
        label_zh, label_en = _label_pair(quote)
        items.append({
            "layer": "entity", "label": label_zh, "labelEn": label_en,
            "semantic_roles": roles, "source_channel": "llm",
            "ontology_node_id": matched, "taskCode": task_code,
            "confidence": 0.82 if task else (0.68 if matched else 0.55),
            "needs_review": not bool(task), "evidence": ev,
        })

    # 优先保留标准术语与 DM2 关系候选，其次兜底候选
    items.sort(key=lambda x: -float(x.get("confidence") or 0))
    return {"items": items[:_MAX_ITEMS]}

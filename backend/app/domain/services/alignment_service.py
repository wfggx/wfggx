"""术语对齐领域服务（灌数段4）。

五分类判定（继承 S6）：existing / synonym_acronym / new / conflict / domain_extension。
规则通道实现：以术语词典扫描段落，按命中来源与上下文信号分类；
无匹配但符合领域构词模式→new；同一 surface 命中多术语→conflict；
命中且上下文含扩展信号（如"扩展/延伸至/包括"）→domain_extension。
低置信(<阈值)强制 needs_review，绝不静默套用最近术语。
"""
from __future__ import annotations

import json
import re
from collections import defaultdict

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequestError, NotFoundError
from app.domain.services import audit_service
from app.domain.services.term_match import (
    build_pattern, is_stopword_surface, normalize_key,
)
from app.infrastructure.repositories import alignment_repo, document_repo

_settings = get_settings()

# 领域构词模式：中文"XX作战/火力/指挥/控制/规则/目标/部队/职能"等、英文多词大写短语
_DOMAIN_CN = re.compile(r"[\u4e00-\u9fff]{2,8}(?:作战|火力|指挥|控制|规则|目标|部队|职能|行动|力量|区域|效果)")
_DOMAIN_EN = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b")
_EXTEND_SIGNAL = re.compile(r"扩展|延伸|拓展|包括|涵盖|适用于|extends?|includes?|expands?", re.IGNORECASE)


def _classify_surface(surface: str, para_text: str, canonical_map: dict[str, int],
                      alias_map: dict[str, list[dict]],
                      hit_key: str | None = None) -> tuple[str, int | None, float]:
    """返回 (match_type, target_term_id, confidence)。

    hit_key 为提取阶段记录的归一化命中 key；有则直接复用，避免从 surface
    原文反推导致词形不一致（如复数/连字符原文无法命中词典）。
    """
    key = hit_key or normalize_key(surface)
    hits: dict[int, dict] = {}
    # canonical 完全一致（existing，含 label_en 英文别名）
    if key in canonical_map:
        hits[canonical_map[key]] = {"kind": "existing"}
    # 别名/缩写命中（synonym_acronym）
    for a in alias_map.get(key, []):
        hits[a["term_id"]] = {"kind": "synonym_acronym", "label_type": a["label_type"]}

    if len(hits) > 1:
        # 同一 surface 指向多个术语 → conflict（互斥定义待人工裁决）
        return "conflict", None, 0.55
    if len(hits) == 1:
        tid, info = next(iter(hits.items()))
        if _EXTEND_SIGNAL.search(para_text):
            # 命中但有语义扩展信号 → domain_extension
            return "domain_extension", tid, 0.6
        if info["kind"] == "existing":
            return "existing", tid, 0.92
        conf = 0.85 if info.get("label_type") == "abbr" else 0.78
        return "synonym_acronym", tid, conf
    # 无匹配 → new（低置信，强制复核）
    return "new", None, 0.5


_KEY_BUCKET: dict = {"key": None, "byToken": {}, "byChar": {}}


def _candidate_keys(text: str, keys: set[str]) -> list[str]:
    """首词/首字倒排预筛：避免每段对完整词典全量跑正则。"""
    sig = (id(keys), len(keys))
    if _KEY_BUCKET["key"] != sig:
        by_token: dict[str, list[str]] = {}
        by_char: dict[str, list[str]] = {}
        for key in keys:
            if not key or len(key) < 2:
                continue
            if re.match(r"[A-Za-z0-9]", key):
                tok = re.split(r"[\s\-/]+", key.lower())[0]
                by_token.setdefault(tok, []).append(key)
            else:
                by_char.setdefault(key[0], []).append(key)
        _KEY_BUCKET.update(key=sig, byToken=by_token, byChar=by_char)
    out: list[str] = []
    seen: set[str] = set()
    for tok in set(re.findall(r"[a-z0-9]+", text.lower())):
        for key in _KEY_BUCKET["byToken"].get(tok, []):
            if key not in seen:
                seen.add(key)
                out.append(key)
    for ch in set(re.findall(r"[\u4e00-\u9fff]", text)):
        for key in _KEY_BUCKET["byChar"].get(ch, []):
            if key not in seen:
                seen.add(key)
                out.append(key)
    return out


def _extract_surfaces(text: str, canonical_map: dict[str, int],
                      alias_map: dict[str, list[dict]]) -> dict[str, str]:
    """扫描段落，返回 {surface原文: 归一化命中key}。

    词典命中走词形归一匹配（单复数/连字符/大小写），并把命中 key 一并返回，
    供 _classify_surface 直接复用——这是修复"对齐错配"的关键。
    """
    found: dict[str, str] = {}
    sig = (len(canonical_map), len(alias_map))
    if _KEY_BUCKET.get("dictSig") != sig:
        _KEY_BUCKET["dictSig"] = sig
        _KEY_BUCKET["allKeys"] = set(canonical_map) | set(alias_map)
    # 词典命中（倒排预筛后逐词形归一匹配）
    for key in _candidate_keys(text, _KEY_BUCKET["allKeys"]):
        pat = build_pattern(key)
        if not pat:
            continue
        for m in pat.finditer(text):
            surface = text[m.start():m.end()]
            # 词典命中优先：不被后续构词模式覆盖
            found[surface] = key
    # 领域构词模式（补充 new 候选）——过滤停用词/散文片段误报
    for rx in (_DOMAIN_CN, _DOMAIN_EN):
        for m in rx.finditer(text):
            surface = m.group(0).strip()
            if len(surface) < 2 or is_stopword_surface(surface):
                continue
            found.setdefault(surface, normalize_key(surface))
    return found


def analyze(db: Session, *, document_id: int, idempotency_key: str | None,
            user_id: int, user_name: str) -> dict:
    """段4：生成术语对齐候选（幂等）。前置：画像 confirmed。"""
    ver = alignment_repo.get_latest_confirmed_version(db, document_id)
    if not ver:
        raise BadRequestError("文档无已确认画像，禁止术语对齐")

    if idempotency_key:
        cached = document_repo.get_idempotency(db, idempotency_key)
        if cached:
            result = json.loads(cached["result_json"])
            result["idempotent"] = True
            return result

    doc = db.execute(text("SELECT * FROM document WHERE id=:id"), {"id": document_id}).mappings().first()
    if not doc:
        raise NotFoundError("文档不存在")

    paragraphs, _ = document_repo.list_paragraphs(db, ver["id"], None, 10000, 0)
    terms, alias_map, canonical_map = alignment_repo.load_term_dict(db, _settings.max_clearance_level)

    candidates: list[dict] = []
    by_surface: dict[str, list[str]] = defaultdict(list)
    for p in paragraphs:
        para_text = p["text"]
        for surface, key in _extract_surfaces(para_text, canonical_map, alias_map).items():
            match_type, tid, conf = _classify_surface(surface, para_text, canonical_map, alias_map, hit_key=key)
            needs_review = conf < _settings.confidence_threshold
            candidates.append({
                "para_id": p["id"], "surface": surface, "match_type": match_type,
                "target_term_id": tid,
                "confidence": round(conf, 3), "needs_review": needs_review,
            })
            by_surface[surface].append(match_type)

    inserted = alignment_repo.insert_candidates(db, ver["id"], candidates)
    distribution: dict[str, int] = defaultdict(int)
    for c in candidates:
        distribution[c["match_type"]] += 1

    result = {
        "document_id": document_id, "version_id": ver["id"],
        "total": len(candidates), "inserted": inserted,
        "distribution": dict(distribution),
        "term_dict_size": len(terms), "idempotent": False,
    }
    if idempotency_key:
        document_repo.save_idempotency(db, idempotency_key, result)
    audit_service.record(
        db, user_id, user_name, "alignment_analyze", "document",
        resource_id=str(document_id), after=result, clearance=doc["classification"],
    )
    db.commit()
    return result


def decide(db: Session, *, candidate_id: int, decision: str, note: str | None,
           user_id: int, user_name: str) -> dict:
    """裁决对齐候选（approved/rejected），写审计。"""
    if decision not in ("approved", "rejected"):
        raise BadRequestError("decision 只能是 approved/rejected")
    c = alignment_repo.get_candidate(db, candidate_id)
    if not c:
        raise NotFoundError("候选不存在")
    before = {"decision": c["decision"]}
    updated = alignment_repo.decide_candidate(db, candidate_id, decision, user_id)
    audit_service.record(
        db, user_id, user_name, "alignment_decision", "term_alignment_candidate",
        resource_id=str(candidate_id), before=before, after={"decision": decision, "note": note},
    )
    db.commit()
    return updated  # type: ignore[return-value]

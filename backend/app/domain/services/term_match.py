"""术语词形归一与匹配（精准度底座）。

抽取漏项与对齐错配的共同根因：字面精确匹配无法覆盖英文条令里大量
词形变体（单复数、连字符/空格、大小写、冠词、常见缩写后缀）。本模块
提供唯一的归一化规则，供 run_term_extraction 与 alignment_service 共用，
确保"测量尺子"与"实际行为"一致。

设计原则：
- 只做保守、可逆的归一，绝不把两个不同术语折叠成同一个（避免误合并）。
- 匹配仍返回原文中的精确 (start, end)，证据锚点不失真。
- 中文无词形变化，仅做首尾空白与全半角空格折叠。
"""
from __future__ import annotations

import re

# 英文停用词：全部由这些词组成的 surface 无领域含义，仅作候选时过滤。
# 注意：不收录 joint/force/rule 等领域实词，避免误杀真实术语。
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "at", "for",
    "no", "not", "by", "with", "is", "are", "be", "as", "that",
    "this", "from", "it", "its", "which", "than", "then", "so", "if", "but",
    "movement", "time", "unit", "scale", "measure", "united", "states",
    "national", "guard", "reserve", "civilians", "regular", "civilian",
    "percent", "number", "between", "required", "all", "which", "where",
}

# 常见英文缩写后缀/单位，用于生成可匹配变体（保守：仅在词尾）
_IRREGULAR_PLURAL = {
    "forces": "force", "armies": "army", "areas": "area", "zones": "zone",
    "activities": "activity", "capabilities": "capability", "doctrines": "doctrine",
    "objectives": "objective", "operations": "operation", "missions": "mission",
    "principles": "principle", "systems": "system", "teams": "team",
}


def is_cjk(s: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", s))


def normalize_key(surface: str) -> str:
    """归一化为可比较的 key（用于对齐映射去重）。

    英文：小写、连字符/斜杠→空格、折叠空白、剥离首尾冠词、复数→单数。
    中文：仅折叠空白。
    """
    s = (surface or "").strip()
    if not s:
        return ""
    if is_cjk(s):
        return re.sub(r"\s+", "", s)
    s = s.lower()
    s = re.sub(r"[-–/]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # 剥离首尾冠词
    s = re.sub(r"^(?:the|a|an)\s+", "", s)
    # 复数归一（仅词尾，且单词长度足够）
    parts = []
    for w in s.split(" "):
        if w in _IRREGULAR_PLURAL:
            w = _IRREGULAR_PLURAL[w]
        elif len(w) > 4 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("es") and not w.endswith(("ss", "us", "is")):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
            w = w[:-1]
        parts.append(w)
    return " ".join(parts)


def is_stopword_surface(surface: str) -> bool:
    """判断是否为停用词/散文片段（不应作为领域术语候选）。

    仅当归一化后所有词都落在 STOPWORDS 时才判为停用词——保守策略，
    只要包含一个领域实词（joint/force/rule...）就保留。
    """
    key = normalize_key(surface)
    if not key or len(key) < 3:
        return True
    if is_cjk(surface):
        return False
    words = [w for w in key.split(" ") if w]
    if not words:
        return True
    if all(w in STOPWORDS for w in words):
        return True
    # 短碎片：≤2 词且含虚词连接（of/no/to/between/and）→ 多为表格表头/否定短语
    FUNCTION_WORDS = {"of", "no", "to", "and", "between", "or", "the", "a", "an", "by", "for"}
    if len(words) <= 2 and any(w in FUNCTION_WORDS for w in words):
        return True
    return False


def build_pattern(surface: str, *, allow_plural: bool = True) -> re.Pattern | None:
    """为 surface 构造保守的匹配正则，保留原文精确位置。

    覆盖：大小写、连字符/空格互换、可选复数后缀、词边界。
    中文不做词形变化，直接字面 + 边界（中文边界用前后非词字符近似）。
    """
    s = (surface or "").strip()
    if len(s) < 2:
        return None
    if is_cjk(s):
        # 中文：字面匹配，不要求严格边界（中文无空格分词）
        return re.compile(re.escape(s), re.UNICODE)

    # 英文：分词，允许 [-–/ ] 互换
    tokens = [t for t in re.split(r"[\s\-–/]+", s) if t]
    if not tokens:
        return None
    segs: list[str] = []
    for i, tok in enumerate(tokens):
        if i > 0:
            segs.append(r"[\s\-–/]+")
        esc = re.escape(tok)
        if allow_plural and len(tok) > 3:
            low = tok.lower()
            if low.endswith("y") and len(tok) > 4:
                # capability → capabilities（y→ies）
                esc = esc[:-1] + r"(?:y|ies)"
            elif low.endswith("s") and not low.endswith(("ss", "us", "is")):
                # 词本身已是复数：允许去掉 -s/-es 的单数形式
                esc = esc[:-1] + r"(?:e?s)?"
            else:
                # 单数词：允许 -s/-es 复数，\b 保证不命中 teamwork
                esc += r"(?:e?s)?"
        segs.append(esc)
    body = "".join(segs)
    # 词边界：英文用 \b；首尾允许出现的标点由 \b 处理
    return re.compile(r"\b" + body + r"\b", re.IGNORECASE)


def match_spans(text: str, surface: str, *, allow_plural: bool = True) -> list[tuple[int, int]]:
    """返回 surface 在 text 中的所有精确匹配区间 (start, end)。"""
    pat = build_pattern(surface, allow_plural=allow_plural)
    if not pat:
        return []
    return [(m.start(), m.end()) for m in pat.finditer(text)]

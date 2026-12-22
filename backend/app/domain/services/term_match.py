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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力

# 英文停用词：全部由这些词组成的 surface 无领域含义，仅作候选时过滤。
# 注意：不收录 joint/force/rule 等领域实词，避免误杀真实术语。
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "at", "for", # 按业务契约完成当前步骤处理
    "no", "not", "by", "with", "is", "are", "be", "as", "that", # 按业务契约完成当前步骤处理
    "this", "from", "it", "its", "which", "than", "then", "so", "if", "but", # 按业务契约完成当前步骤处理
    "movement", "time", "unit", "scale", "measure", "united", "states",  # 处理度量
    "national", "guard", "reserve", "civilians", "regular", "civilian", # 按业务契约完成当前步骤处理
    "percent", "number", "between", "required", "all", "which", "where", # 按业务契约完成当前步骤处理
}

# 常见英文缩写后缀/单位，用于生成可匹配变体（保守：仅在词尾）
_IRREGULAR_PLURAL = {
    "forces": "force", "armies": "army", "areas": "area", "zones": "zone", # 映射 forces → force", "armies": "army", "areas": "area", "zones": "zone，用于筛选与中文展示
    "activities": "activity", "capabilities": "capability", "doctrines": "doctrine",  # 处理能力、活动
    "objectives": "objective", "operations": "operation", "missions": "mission", # 映射 objectives → objective", "operations": "operation", "missions": "mission，用于筛选与中文展示
    "principles": "principle", "systems": "system", "teams": "team", # 映射 principles → principle", "systems": "system", "teams": "team，用于筛选与中文展示
}


def is_cjk(s: str) -> bool: # 调用 is_cjk：执行对应业务步骤
    return bool(re.search(r"[\u4e00-\u9fff]", s)) # 调用 search：执行对应业务步骤


def normalize_key(surface: str) -> str: # 调用 normalize_key：执行对应业务步骤
    """归一化为可比较的 key（用于对齐映射去重）。

    英文：小写、连字符/斜杠→空格、折叠空白、剥离首尾冠词、复数→单数。
    中文：仅折叠空白。
    """
    s = (surface or "").strip() # 调用 strip：执行对应业务步骤
    if not s:  # 条件判定：not s:，命中后进入对应处理分支
        return "" # 返回当前计算或渲染结果
    if is_cjk(s):  # 条件判定：is_cjk(s):，命中后进入对应处理分支
        return re.sub(r"\s+", "", s) # 调用 sub：执行对应业务步骤
    s = s.lower() # 调用 lower：执行对应业务步骤
    s = re.sub(r"[-–/]+", " ", s) # 调用 sub：执行对应业务步骤
    s = re.sub(r"\s+", " ", s).strip() # 调用 strip：执行对应业务步骤
    # 剥离首尾冠词
    s = re.sub(r"^(?:the|a|an)\s+", "", s)
    # 复数归一（仅词尾，且单词长度足够）
    parts = []
    for w in s.split(" "):  # 遍历处理：w in s.split(" "):，逐项执行下方逻辑
        if w in _IRREGULAR_PLURAL:  # 条件判定：w in _IRREGULAR_PLURAL:，命中后进入对应处理分支
            w = _IRREGULAR_PLURAL[w] # 设定 w：保存当前步骤处理结果
        elif len(w) > 4 and w.endswith("ies"):  # 条件判定：f len(w) > 4 and w.endswith("ies"):，命中后进入对应处理分支
            w = w[:-3] + "y" # 设定 w：保存当前步骤处理结果
        elif len(w) > 3 and w.endswith("es") and not w.endswith(("ss", "us", "is")):  # 条件判定：f len(w) > 3 and w.endswith("es") and not w.e，命中后进入对应处理分支
            w = w[:-2] # 设定 w：保存当前步骤处理结果
        elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):  # 条件判定：f len(w) > 3 and w.endswith("s") and not w.en，命中后进入对应处理分支
            w = w[:-1] # 设定 w：保存当前步骤处理结果
        parts.append(w) # 调用 append：追加条目到集合
    return " ".join(parts) # 调用 join：执行对应业务步骤


def is_stopword_surface(surface: str) -> bool: # 调用 is_stopword_surface：执行对应业务步骤
    """判断是否为停用词/散文片段（不应作为领域术语候选）。

    仅当归一化后所有词都落在 STOPWORDS 时才判为停用词——保守策略，
    只要包含一个领域实词（joint/force/rule...）就保留。
    """
    key = normalize_key(surface) # 调用 normalize_key：执行对应业务步骤
    if not key or len(key) < 3:  # 条件判定：not key or len(key) < 3:，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    if is_cjk(surface):  # 条件判定：is_cjk(surface):，命中后进入对应处理分支
        return False # 返回当前计算或渲染结果
    words = [w for w in key.split(" ") if w] # 调用 split：执行对应业务步骤
    if not words:  # 条件判定：not words:，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    if all(w in STOPWORDS for w in words):  # 条件判定：all(w in STOPWORDS for w in words):，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    # 短碎片：≤2 词且含虚词连接（of/no/to/between/and）→ 多为表格表头/否定短语
    FUNCTION_WORDS = {"of", "no", "to", "and", "between", "or", "the", "a", "an", "by", "for"}
    if len(words) <= 2 and any(w in FUNCTION_WORDS for w in words):  # 条件判定：len(words) <= 2 and any(w in FUNCTION_WORDS f，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    return False # 返回当前计算或渲染结果


def build_pattern(surface: str, *, allow_plural: bool = True) -> re.Pattern | None: # 调用 build_pattern：执行对应业务步骤
    """为 surface 构造保守的匹配正则，保留原文精确位置。

    覆盖：大小写、连字符/空格互换、可选复数后缀、词边界。
    中文不做词形变化，直接字面 + 边界（中文边界用前后非词字符近似）。
    """
    s = (surface or "").strip() # 调用 strip：执行对应业务步骤
    if len(s) < 2:  # 条件判定：len(s) < 2:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    if is_cjk(s):  # 条件判定：is_cjk(s):，命中后进入对应处理分支
        # 中文：字面匹配，不要求严格边界（中文无空格分词）
        return re.compile(re.escape(s), re.UNICODE)

    # 英文：分词，允许 [-–/ ] 互换
    tokens = [t for t in re.split(r"[\s\-–/]+", s) if t]
    if not tokens:  # 条件判定：not tokens:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    segs: list[str] = [] # 接口入参 segs，由调用方按契约传入
    for i, tok in enumerate(tokens):  # 遍历处理：i, tok in enumerate(tokens):，逐项执行下方逻辑
        if i > 0:  # 条件判定：i > 0:，命中后进入对应处理分支
            segs.append(r"[\s\-–/]+") # 调用 append：追加条目到集合
        esc = re.escape(tok) # 调用 escape：执行对应业务步骤
        if allow_plural and len(tok) > 3:  # 条件判定：allow_plural and len(tok) > 3:，命中后进入对应处理分支
            low = tok.lower() # 调用 lower：执行对应业务步骤
            if low.endswith("y") and len(tok) > 4:  # 条件判定：low.endswith("y") and len(tok) > 4:，命中后进入对应处理分支
                # capability → capabilities（y→ies）
                esc = esc[:-1] + r"(?:y|ies)"
            elif low.endswith("s") and not low.endswith(("ss", "us", "is")):  # 条件判定：f low.endswith("s") and not low.endswith(("ss，命中后进入对应处理分支
                # 词本身已是复数：允许去掉 -s/-es 的单数形式
                esc = esc[:-1] + r"(?:e?s)?"
            else:  # 兜底分支：上述条件均未命中时执行
                # 单数词：允许 -s/-es 复数，\b 保证不命中 teamwork
                esc += r"(?:e?s)?"
        segs.append(esc) # 调用 append：追加条目到集合
    body = "".join(segs)  # 设定 请求体：请求体
    # 词边界：英文用 \b；首尾允许出现的标点由 \b 处理
    return re.compile(r"\b" + body + r"\b", re.IGNORECASE)


def match_spans(text: str, surface: str, *, allow_plural: bool = True) -> list[tuple[int, int]]: # 调用 match_spans：执行对应业务步骤
    """返回 surface 在 text 中的所有精确匹配区间 (start, end)。"""
    pat = build_pattern(surface, allow_plural=allow_plural) # 调用 build_pattern：执行对应业务步骤
    if not pat:  # 条件判定：not pat:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    return [(m.start(), m.end()) for m in pat.finditer(text)] # 调用 finditer：执行对应业务步骤

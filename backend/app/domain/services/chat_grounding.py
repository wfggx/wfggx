"""对话助手事实保真层（M20）。

设计目标：让 1.5b 小模型的回答"每句话都能逐字回显到原文"。

流水线：
  1) build_facts    —— 从确定性检索结果抽取可回显的事实原文片段（含出处）
  2) split_sentences—— 模型回答按句切分
  3) ground_answer  —— 逐句锚定到事实原文（显式 [F编号] 优先 + 字符 bigram 兜底），
                       并用"数字守卫 / 英文守卫"识别编造内容
  4) 输出 groundedSentences：claim + 原文逐字 quote + 出处 + 核实状态

关键约束：本模块是纯函数、零 IO、零外部依赖，便于单测与小模型无关地稳定运行。
模型只组织语言；事实真伪由本模块确定性判定。
"""
from __future__ import annotations

import re

# 数字（含千分位/小数），用于"数字守卫"
_NUM_RE = re.compile(r"\d[\d,.]*")
# 连续英文串（≥4 字母），用于"英文守卫"——防照搬 labelEn / 英文表名
_EN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{3,}")
# 显式引用标记 [F1] / [F12]
_REF_RE = re.compile(r"\[F(\d+)\]", re.IGNORECASE)
# 中文句子切分点
_SENT_SPLIT = re.compile(r"(?<=[。！？；!?\n])")
# 中文字符（用于 bigram 归一化时剔除空白与标点）
_NON_WORD = re.compile(r"[\s，,、：:；;（）()\[\]【】\"'“”‘’—\-]+")


def _bigrams(text: str) -> set[str]:
    """字符级 bigram——中文无需分词即可做稳健的相似度匹配。"""
    s = _NON_WORD.sub("", text or "")
    if not s:
        return set()
    if len(s) == 1:
        return {s}
    return {s[i:i + 2] for i in range(len(s) - 1)}


def build_facts(tool: dict) -> list[dict]:
    """从统一检索结果中抽取可逐字回显的事实片段。

    每条事实含：id（F1/F2…）、text（原文逐字）、meta（出处）。
    优先取 rawQuote（完整证据原文）> quote > definition > text。
    """
    facts: list[dict] = []
    for it in (tool.get("items", []) or []):
        if not isinstance(it, dict):
            continue
        quote = (it.get("rawQuote") or it.get("quote") or it.get("definition")
                 or it.get("text") or "")
        if not quote:
            continue
        i = len(facts) + 1  # 连续编号，跳过空项不留号
        facts.append({
            "id": f"F{i}",
            "text": str(quote),
            "meta": {
                "doc": it.get("doc") or it.get("doc_title") or it.get("title") or None,
                "page": it.get("page") or it.get("page_no") or None,
                "paragraph": it.get("paragraph") or it.get("paragraph_id") or None,
                "label": (it.get("term") or it.get("label") or it.get("name")
                          or it.get("relation") or it.get("table") or None),
            },
        })
    return facts


def split_sentences(text: str) -> list[str]:
    """把回答切成句子；过短碎片并入上一句由调用方处理。"""
    parts = _SENT_SPLIT.split(text or "")
    out: list[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if out and len(p) <= 1:
            out[-1] += p
        else:
            out.append(p)
    return out


def _fact_numbers(facts: list[dict]) -> set[str]:
    nums: set[str] = set()
    for f in facts:
        nums |= set(_NUM_RE.findall(f["text"]))
    return nums


def _fact_english(facts: list[dict]) -> set[str]:
    words: set[str] = set()
    for f in facts:
        words |= {w.lower() for w in _EN_RE.findall(f["text"])}
    return words


def _resolve_explicit(sentence: str, facts: list[dict]) -> dict | None:
    """解析模型显式标注的 [F编号]，命中则返回事实。"""
    m = _REF_RE.search(sentence)
    if not m:
        return None
    idx = int(m.group(1)) - 1
    return facts[idx] if 0 <= idx < len(facts) else None


def _anchor(sentence: str, facts: list[dict]) -> tuple[dict | None, float]:
    """逐句锚定：显式引用优先，否则用 bigram 覆盖率取最相似事实。"""
    explicit = _resolve_explicit(sentence, facts)
    if explicit is not None:
        return explicit, 1.0
    sb = _bigrams(sentence)
    if not sb:
        return None, 0.0
    best, best_score = None, 0.0
    for f in facts:
        fb = _bigrams(f["text"])
        if not fb:
            continue
        score = len(sb & fb) / len(sb)
        if score > best_score:
            best, best_score = f, score
    return best, round(best_score, 2)


def _strip_refs(text: str) -> str:
    """剔除 [F编号] 引用标记，避免其中的数字被数字守卫误判为编造。"""
    return _REF_RE.sub(" ", text or "")


def ground_answer(answer_text: str, tool: dict, intent: str = "") -> dict:
    """把模型回答逐句锚定到原文事实，识别编造内容。

    返回：
      sentences: [{claim,status,score,reasons,evidence:{id,quote,doc,page,paragraph,label}}]
      facts: 事实原文列表
      fidelity: 保真度 0~1（1 - 编造句占比）
      groundedRatio: 成功锚定到原文的句子占比
    """
    facts = build_facts(tool)
    fact_nums = _fact_numbers(facts)
    fact_en = _fact_english(facts)
    sentences = split_sentences(answer_text)
    grounded: list[dict] = []
    ungrounded = 0
    anchored = 0

    for s in sentences:
        best, score = _anchor(s, facts)
        reasons: list[str] = []
        status = "grounded"

        # 数字守卫：回答中出现在事实里找不到的数字 → 疑似编造统计数字
        # 先剔除 [F编号] 引用标记，避免标记中的序号被误判
        bad_nums = [n for n in set(_NUM_RE.findall(_strip_refs(s))) if n not in fact_nums]
        if bad_nums:
            status = "ungrounded"
            reasons.append("数字无出处")

        # 英文守卫：照搬了事实原文里没有的英文串（如英文表名/英文定义）
        bad_en = [w for w in _EN_RE.findall(s) if w.lower() not in fact_en]
        if bad_en:
            status = "ungrounded"
            reasons.append("英文非原文")

        if best is None or score < 0.18:
            if status != "ungrounded":
                status = "partial"
            reasons.append("语义锚定弱")
        else:
            anchored += 1

        if status == "ungrounded":
            ungrounded += 1

        grounded.append({
            "claim": s,
            "status": status,
            "score": score,
            "reasons": reasons,
            "evidence": ({
                "id": best["id"],
                "quote": best["text"],
                **best["meta"],
            } if best is not None else None),
        })

    total = len(grounded) or 1
    return {
        "sentences": grounded,
        "facts": facts,
        "fidelity": round(1 - ungrounded / total, 2),
        "groundedRatio": round(anchored / total, 2),
        "factCount": len(facts),
    }


def should_degrade(grounding: dict, threshold: float = 0.6) -> bool:
    """保真度低于阈值时，模型输出不可信，应降级为确定性事实文本。"""
    if not grounding.get("facts"):
        return False  # 无事实片段时不因守卫误伤而降级
    return grounding.get("fidelity", 1.0) < threshold

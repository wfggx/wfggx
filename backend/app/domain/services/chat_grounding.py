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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力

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


def _bigrams(text: str) -> set[str]: # 调用 _bigrams：执行对应业务步骤
    """字符级 bigram——中文无需分词即可做稳健的相似度匹配。"""
    s = _NON_WORD.sub("", text or "") # 调用 sub：执行对应业务步骤
    if not s:  # 条件判定：not s:，命中后进入对应处理分支
        return set() # 调用 set：设定字段值
    if len(s) == 1:  # 条件判定：len(s) == 1:，命中后进入对应处理分支
        return {s} # 返回当前计算或渲染结果
    return {s[i:i + 2] for i in range(len(s) - 1)} # 调用 len：获取集合长度


def build_facts(tool: dict) -> list[dict]: # 调用 build_facts：执行对应业务步骤
    """从统一检索结果中抽取可逐字回显的事实片段。

    每条事实含：id（F1/F2…）、text（原文逐字）、meta（出处）。
    优先取 rawQuote（完整证据原文）> quote > definition > text。
    """
    facts: list[dict] = [] # 接口入参 facts，由调用方按契约传入
    for it in (tool.get("items", []) or []):  # 遍历处理：数据条目，逐项执行下方逻辑
        if not isinstance(it, dict):  # 条件判定：not isinstance(it, dict):，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        quote = (it.get("rawQuote") or it.get("quote") or it.get("definition")  # 设定 quote：权威定义
                 or it.get("text") or "") # 调用 get：按键读取字段值
        if not quote:  # 条件判定：not quote:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        i = len(facts) + 1  # 连续编号，跳过空项不留号
        facts.append({ # 调用 append：追加条目到集合
            "id": f"F{i}", # 映射 id → f"F{i}，用于筛选与中文展示
            "text": str(quote), # 映射 text → str(quote)，用于筛选与中文展示
            "meta": { # 映射 meta → {，用于筛选与中文展示
                "doc": it.get("doc") or it.get("doc_title") or it.get("title") or None,  # 处理标题
                "page": it.get("page") or it.get("page_no") or None,  # 处理页码
                "paragraph": it.get("paragraph") or it.get("paragraph_id") or None, # 映射 paragraph → it.get("paragraph") or it.get("paragraph_id") or None，用于筛选与中文展示
                "label": (it.get("term") or it.get("label") or it.get("name")  # 执行调用：中文字段标签映射、运行术语库、名称
                          or it.get("relation") or it.get("table") or None),  # 处理关系
            },
        })
    return facts # 返回当前计算或渲染结果


def split_sentences(text: str) -> list[str]: # 调用 split_sentences：执行对应业务步骤
    """把回答切成句子；过短碎片并入上一句由调用方处理。"""
    parts = _SENT_SPLIT.split(text or "") # 调用 split：执行对应业务步骤
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    for p in parts:  # 遍历处理：p in parts:，逐项执行下方逻辑
        p = p.strip() # 调用 strip：执行对应业务步骤
        if not p:  # 条件判定：not p:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if out and len(p) <= 1:  # 条件判定：out and len(p) <= 1:，命中后进入对应处理分支
            out[-1] += p # 传入 out[-1] + 参数
        else:  # 兜底分支：上述条件均未命中时执行
            out.append(p) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def _fact_numbers(facts: list[dict]) -> set[str]: # 调用 _fact_numbers：执行对应业务步骤
    nums: set[str] = set() # 接口入参 nums，由调用方按契约传入
    for f in facts:  # 遍历处理：f in facts:，逐项执行下方逻辑
        nums |= set(_NUM_RE.findall(f["text"])) # 调用 findall：执行对应业务步骤
    return nums # 返回当前计算或渲染结果


def _fact_english(facts: list[dict]) -> set[str]: # 调用 _fact_english：执行对应业务步骤
    words: set[str] = set() # 接口入参 words，由调用方按契约传入
    for f in facts:  # 遍历处理：f in facts:，逐项执行下方逻辑
        words |= {w.lower() for w in _EN_RE.findall(f["text"])} # 调用 findall：执行对应业务步骤
    return words # 返回当前计算或渲染结果


def _resolve_explicit(sentence: str, facts: list[dict]) -> dict | None: # 调用 _resolve_explicit：执行对应业务步骤
    """解析模型显式标注的 [F编号]，命中则返回事实。"""
    m = _REF_RE.search(sentence) # 调用 search：执行对应业务步骤
    if not m:  # 条件判定：not m:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    idx = int(m.group(1)) - 1 # 调用 group：执行对应业务步骤
    return facts[idx] if 0 <= idx < len(facts) else None # 调用 len：获取集合长度


def _anchor(sentence: str, facts: list[dict]) -> tuple[dict | None, float]: # 调用 _anchor：执行对应业务步骤
    """逐句锚定：显式引用优先，否则用 bigram 覆盖率取最相似事实。"""
    explicit = _resolve_explicit(sentence, facts) # 调用 _resolve_explicit：执行对应业务步骤
    if explicit is not None:  # 条件判定：explicit is not None:，命中后进入对应处理分支
        return explicit, 1.0 # 返回当前计算或渲染结果
    sb = _bigrams(sentence) # 调用 _bigrams：执行对应业务步骤
    if not sb:  # 条件判定：not sb:，命中后进入对应处理分支
        return None, 0.0 # 返回当前计算或渲染结果
    best, best_score = None, 0.0 # 传入或设定 对应字段：按业务契约赋值
    for f in facts:  # 遍历处理：f in facts:，逐项执行下方逻辑
        fb = _bigrams(f["text"]) # 调用 _bigrams：执行对应业务步骤
        if not fb:  # 条件判定：not fb:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        score = len(sb & fb) / len(sb) # 调用 len：获取集合长度
        if score > best_score:  # 条件判定：score > best_score:，命中后进入对应处理分支
            best, best_score = f, score # 传入或设定 对应字段：按业务契约赋值
    return best, round(best_score, 2) # 调用 round：执行对应业务步骤


def _strip_refs(text: str) -> str: # 调用 _strip_refs：执行对应业务步骤
    """剔除 [F编号] 引用标记，避免其中的数字被数字守卫误判为编造。"""
    return _REF_RE.sub(" ", text or "") # 调用 sub：执行对应业务步骤


def ground_answer(answer_text: str, tool: dict, intent: str = "") -> dict: # 调用 ground_answer：执行对应业务步骤
    """把模型回答逐句锚定到原文事实，识别编造内容。

    返回：
      sentences: [{claim,status,score,reasons,evidence:{id,quote,doc,page,paragraph,label}}]
      facts: 事实原文列表
      fidelity: 保真度 0~1（1 - 编造句占比）
      groundedRatio: 成功锚定到原文的句子占比
    """
    facts = build_facts(tool) # 调用 build_facts：执行对应业务步骤
    if not facts:  # 无检索事实时属于确定性拒答/空态，不启用编造守卫
        sentences = split_sentences(answer_text)  # 仍需逐句展示
        grounded = [{"claim": s, "status": "empty", "score": 0.0,  # 空态句
                     "reasons": ["无检索事实"], "evidence": None} for s in sentences]  # 组装
        return {"sentences": grounded, "facts": facts, "fidelity": 1.0,  # 明确空态不算编造
                "groundedRatio": 0.0, "factCount": 0}  # 返回结果
    fact_nums = _fact_numbers(facts) # 调用 _fact_numbers：执行对应业务步骤
    fact_en = _fact_english(facts) # 调用 _fact_english：执行对应业务步骤
    sentences = split_sentences(answer_text) # 调用 split_sentences：执行对应业务步骤
    grounded: list[dict] = [] # 接口入参 grounded，由调用方按契约传入
    ungrounded = 0 # 设定 ungrounded：保存当前步骤处理结果
    anchored = 0 # 设定 anchored：保存当前步骤处理结果

    for s in sentences:  # 遍历处理：s in sentences:，逐项执行下方逻辑
        best, score = _anchor(s, facts) # 调用 _anchor：执行对应业务步骤
        reasons: list[str] = [] # 接口入参 reasons，由调用方按契约传入
        status = "grounded"  # 设定 状态：状态

        # 数字守卫：回答中出现在事实里找不到的数字 → 疑似编造统计数字
        # 先剔除 [F编号] 引用标记，避免标记中的序号被误判
        bad_nums = [n for n in set(_NUM_RE.findall(_strip_refs(s))) if n not in fact_nums]
        if bad_nums:  # 条件判定：bad_nums:，命中后进入对应处理分支
            status = "ungrounded"  # 设定 状态：状态
            reasons.append("数字无出处") # 调用 append：追加条目到集合

        # 英文守卫：照搬了事实原文里没有的英文串（如英文表名/英文定义）
        bad_en = [w for w in _EN_RE.findall(s) if w.lower() not in fact_en]
        if bad_en:  # 条件判定：bad_en:，命中后进入对应处理分支
            status = "ungrounded"  # 设定 状态：状态
            reasons.append("英文非原文") # 调用 append：追加条目到集合

        if best is None or score < 0.18:  # 条件判定：best is None or score < 0.18:，命中后进入对应处理分支
            if status != "ungrounded":  # 条件判定：状态，命中后进入对应处理分支
                status = "partial"  # 设定 状态：状态
            reasons.append("语义锚定弱") # 调用 append：追加条目到集合
        else:  # 兜底分支：上述条件均未命中时执行
            anchored += 1 # 传入 anchored + 参数

        if status == "ungrounded":  # 条件判定：状态，命中后进入对应处理分支
            ungrounded += 1 # 传入 ungrounded + 参数

        grounded.append({ # 调用 append：追加条目到集合
            "claim": s, # 映射 claim → s，用于筛选与中文展示
            "status": status,  # 处理状态
            "score": score, # 映射 score → score，用于筛选与中文展示
            "reasons": reasons, # 映射 reasons → reasons，用于筛选与中文展示
            "evidence": ({  # 处理证据锚点
                "id": best["id"], # 映射 id → best["id"]，用于筛选与中文展示
                "quote": best["text"], # 映射 quote → best["text"]，用于筛选与中文展示
                **best["meta"], # 按业务契约完成当前步骤处理
            } if best is not None else None), # 按业务契约完成当前步骤处理
        })

    total = len(grounded) or 1  # 设定 总条数：总条数
    return { # 返回当前计算或渲染结果
        "sentences": grounded, # 映射 sentences → grounded，用于筛选与中文展示
        "facts": facts, # 映射 facts → facts，用于筛选与中文展示
        "fidelity": round(1 - ungrounded / total, 2),  # 处理总条数
        "groundedRatio": round(anchored / total, 2),  # 处理总条数
        "factCount": len(facts), # 映射 factCount → len(facts)，用于筛选与中文展示
    }


def should_degrade(grounding: dict, threshold: float = 0.6) -> bool: # 调用 should_degrade：执行对应业务步骤
    """保真度低于阈值时，模型输出不可信，应降级为确定性事实文本。"""
    if not grounding.get("facts"):  # 条件判定：not grounding.get("facts"):，命中后进入对应处理分支
        return False  # 无事实片段时不因守卫误伤而降级
    return grounding.get("fidelity", 1.0) < threshold # 调用 get：按键读取字段值

"""条令知识条目领域服务（M41：从"图谱浏览"到"一条一条条令规定"）。

设计定位：现有 6600 知识实例是"词汇/要素级"表示，无法直接回答
"某装备执行什么任务、遵循什么规则、在什么环境下达成什么效果"这类规定级问题。
本服务在真实段落与既有实例/本体之上补齐"规定级知识条目层"：
1. 把 PDF 按行切分的段落片段重组为连贯语段（保留原始段落编号与页码）；
2. 用条令规范性语言模式识别规定句，抽取五槽：主体/任务/规则/环境/效果；
3. 每个槽位值必须是原文逐字子串，并挂接到既有知识实例与本体节点；
4. 条目落库后支持结构化检索、自然语言检索、实例反查与人工修订；
5. 新文档导入全链路自动调用本服务，不依赖人工脚本补数。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import hashlib  # 生成规定句去重指纹
import json  # 序列化槽位与证据 JSON
import re  # 条令规范性语言模式匹配
from collections import Counter, defaultdict  # 统计槽位覆盖、分级与关系倒排
from datetime import datetime, timezone  # 生成统一 UTC 时间戳

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

from app.core.errors import BadRequestError, NotFoundError  # 统一业务异常
from app.domain.services import audit_service  # 复用审计留痕服务

# 规范性情态词：条令规定的核心语言标记
MODAL = re.compile(
    r"\b(must|shall|should|will|is to|are to|is required to|are required to|"
    r"has to|have to|need to|may|not permitted|prohibited)\b|必须|应当|不得|禁止|须|遵循|按照", re.I)
# 任务/行动动词：用于抽取行动短语与判定规定句
TASK_VERB = re.compile(
    r"\b(conduct|execute|perform|employ|deploy|move|engage|attack|defend|reconnoiter|"
    r"coordinate|integrate|provide|establish|maintain|sustain|destroy|capture|repel|"
    r"support|assess|plan|control|secure|protect|reduce|clear|occupy|withdraw|"
    r"deliver|utilize|use|train|lead|command|manage|supervise|close|"
    r"attach|augment|position|relay|detect|neutralize|bypass|contain|isolate|"
    r"proof|mark|report)\b|"
    r"遂行|执行|实施|组织|部署|使用|机动|打击|防护|保障|侦察|协同|建立|维持|控制", re.I)
# 环境条件/时机/前提
CONDITION = re.compile(
    r"\b(when|if|while|during|under|prior to|before|after|unless|where|"
    r"in\s+[\w\s\-]{1,40}\s+(?:conditions?|environment|terrain|weather|area|zone|situation|season))\b|"
    r"在[\u4e00-\u9fff\w\s]{1,30}(?:条件|环境|情况|地形|地域|气象|时)|当[\u4e00-\u9fff\w\s]{1,30}时|根据|依据", re.I)
# 预期效果/目的（排除 is to / are to 这类规范性半助动词）
EFFECT = re.compile(
    r"(?<!is )(?<!are )\b(to\s+(?:achieve|ensure|maintain|defeat|destroy|protect|gain|secure|"
    r"support|enable|prevent|reduce|facilitate|accomplish|sustain|create|"
    r"establish|improve|minimize|maximize|close|capture|repel)|"
    r"so\s+that|in\s+order\s+to|for\s+the\s+purpose\s+of|thereby)\b|"
    r"以(?:确保|达成|实现|保证|达到|便)|从而|目的是", re.I)
# 执行主体：条令常见装备/单位/指挥员名词短语
SUBJECT = re.compile(
    r"\b(?:The\s+)?([A-Z][A-Za-z0-9\-/&]*(?:\s+(?:of|and|the|for|[A-Z][A-Za-z0-9\-/&]*)){0,8}"
    r"\s+(?:battalion|brigade|company|platoon|division|corps|force|forces|unit|units|"
    r"commander|commanders|leader|leaders|soldier|soldiers|team|teams|element|elements|"
    r"system|systems|weapon|weapons|aircraft|vehicle|vehicles|tank|tanks|artillery|"
    r"section|squad|battery|troop|command|headquarters|infantry|armor|aviation|"
    r"officer|personnel|organization|leadership|police|engineer|engineers))\b|"
    r"([\u4e00-\u9fff]{2,14}(?:旅|营|连|排|班|分队|部队|集群|装备|系统|指挥员|单位|人员|火力|装甲|步兵|航空))")
# 页眉/页脚/目录/清单噪声行
NOISE = re.compile(
    r"^(?:https?://|\d{1,3}\s*$|[\W_]+$|[\uf0b7\u2022\d\s]+$|"
    r"(?:ART|ADRP|ATP|FM|JP|AR|DA|TC|MCRP|MCWP)\s*\d|"
    r"SECTION|CHAPTER|TABLE|FIGURE|GLOSSARY|INDEX|APPENDIX|"
    r"\d{1,2}\s+Yes/No|\d{2}\s+Time\s+To|Distribution Restriction|"
    r"Headquarters,|This publication|To receive|Army Knowledge Online|"
    r"[A-Z][a-z]+\s+\d{4}\s*$)", re.I)
# 行内页眉干扰串，仅用于模式匹配，不改写原文证据
HEADER_INLINE = re.compile(
    r"\s*(?:ART\s+\d+\.\d+:\s*The Movement and Maneuver Warfighting Function|"
    r"\d{1,2}\s+October\s+2015\s+ADRP\s+1-03\s+\d+-\d+|"
    r"ADRP\s+1-03\s+\d+-\d+)\s*", re.I)
# 句子切分：英文句点与中文句读
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])|(?<=[。；！？])\s*")
# 项目符号清洗
BULLET = re.compile(r"[\uf0b7\u2022●▪]+\s*")
# 槽位中文标签，供查询解析与前端展示
SLOT_LABELS = {"subject": "执行主体", "task": "任务行动", "rule": "遵循规则",
               "condition": "环境条件", "effect": "预期效果"}
# M42 扩展维度：五槽之上补齐真实条令使用所需的十个判定维度
EXTENDED_LABELS = {
    "basis": "依据出处", "timing": "时机阶段", "location": "空间地域",
    "target": "作用对象", "means": "手段资源", "exceptions": "约束例外",
    "measure": "量化指标", "command": "指挥协同",
}
ALL_SLOT_LABELS = {**SLOT_LABELS, **EXTENDED_LABELS}
# 规范强度中文标签，供问答与前端展示
STRENGTH_LABELS = {"mandatory": "强制", "recommended": "建议",
                   "permissive": "许可", "prohibitive": "禁止"}
# 规范强度与极性：必须/建议/许可/禁止四类强制程度，禁止性规定单独可检索
PROHIBITION = re.compile(r"\b(?:must\s+not|shall\s+not|will\s+not|not\s+permitted|"
                         r"prohibit\w*|forbid\w*|cannot|may\s+not|do\s+not|never)\b|"
                         r"不得|禁止|不允许|严禁", re.I)
MANDATORY = re.compile(r"\b(?:must|shall|is\s+required\s+to|are\s+required\s+to|has\s+to|have\s+to|is\s+to|are\s+to)\b|必须|应当|须", re.I)
RECOMMENDED = re.compile(r"\bshould\b|建议|宜", re.I)
PERMISSIVE = re.compile(r"\b(?:may|can|authorized\s+to)\b|可以|允许", re.I)
# 扩展维度锚定模式：均在原文逐字子串范围内匹配，不改写证据
BASIS_PAT = re.compile(
    r"\b(?:per|in\s+accordance\s+with|IAW|according\s+to|as\s+prescribed\s+in)\s+"
    r"[A-Z]{2,6}[\s\-]*\d[\d\-\.]*|\((?:FM|JP|AR|ATP|ADRP|TC|MCRP|MCWP)\s*[\d\-\.]+\)", re.I)
TIMING_PAT = re.compile(
    r"\b(?:prior\s+to|before|after|during|when|while|upon|once|at\s+the\s+(?:beginning|end|start|completion)|"
    r"in\s+the\s+(?:initial|subsequent|final)\s+(?:phase|stages?))\b[^,;:.!?]{0,70}", re.I)
LOCATION_PAT = re.compile(
    r"\b(?:in\s+the\s+(?:area\s+of\s+operations|AO|sector|zone|region|vicinity|battlefield|area)|"
    r"at\s+the|within\s+(?:the\s+)?[A-Za-z\-\s]{2,30}|on\s+the\s+(?:flank|terrain)|"
    r"urban|mountainous|desert|forest)\b[^,;:.!?]{0,55}", re.I)
TARGET_PAT = re.compile(
    r"\b(?:enemy|hostile(?:\s+force)?|friendly(?:\s+force)?|opposing\s+force|"
    r"target|objective|attacker|defender)\b(?:\s+[A-Za-z\-]+){0,3}", re.I)
MEANS_PAT = re.compile(
    r"\b(?:by\s+means\s+of|using|utilizing|through\s+the\s+use\s+of|"
    r"with\s+(?:the\s+)?(?:support|assistance|aid|fires)|employing)\b[^,;:.!?]{0,70}", re.I)
CONSTRAINT_PAT = re.compile(
    r"\b(?:except(?:\s+when|\s+as)?|unless|however|otherwise|not\s+permitted|"
    r"prohibited|limited\s+to|no\s+more\s+than|must\s+not|shall\s+not)\b[^,;:.!?]{0,70}", re.I)
MEASURE_PAT = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:km|kilometers?|meters?|miles?|minutes?|hours?|days?|seconds?|"
    r"percent|%|mph|meters?\s+per\s+minute)\b(?:\s+[A-Za-z\-]+){0,2}|"
    r"\b(?:rate|distance|limit|threshold|minimum|maximum)\s+of\s+\d+(?:\.\d+)?\s*[A-Za-z%]+", re.I)
COMMAND_PAT = re.compile(
    r"\b(?:under\s+(?:the\s+)?(?:operational\s+control|command|control)\s+of|"
    r"coordinated\s+with|in\s+support\s+of|directed\s+by|assigned\s+to)\b[^,;:.!?]{0,60}", re.I)
# 英文高频虚词：用于判定 PDF 拆词拼接时的真实词边界
COMMON_WORDS = {
    "the", "and", "of", "to", "in", "a", "an", "is", "are", "will", "must", "shall",
    "should", "may", "can", "for", "by", "with", "on", "at", "from", "as", "or", "be",
    "that", "which", "this", "it", "its", "their", "his", "her", "not", "no", "but",
    "if", "when", "while", "during", "before", "after", "under", "over", "through",
    "than", "then", "also", "such", "other", "into", "out", "upon", "each", "all",
    "any", "one", "two", "three", "has", "have", "had", "been", "being", "do", "does",
    "can", "used", "use", "using", "provide", "provide", "support", "conduct", "control",
    "en", "ry", "via", "per", "re", "de", "pre", "sub", "inter", "non",
    "entry", "assault", "intent", "penetration", "maneuver", "objective",
    "information", "commander", "commanders", "mission", "tactical", "national",
    "components", "collective", "prepare", "supplies", "planning", "documentation",
    "requirements", "personnel", "station", "facilities", "operational",
    "amphibious", "reconnaissance", "infantry", "artillery", "defense", "offense",
}
# 清单/页眉噪声句：即便长度达标也不构成条令规定
NOISE_SENT = re.compile(
    r"\b(?:Yes/No|Time\s+To|Distribution\s+Restriction|Headquarters,|"
    r"This\s+publication|To\s+receive|Army\s+Knowledge\s+Online)\b|"
    r"^\s*(?:ART|ADRP|ATP|FM|JP|AR|TC|MCRP|MCWP)\s*\d", re.I)


def _now() -> str:  # 统一时间戳
    """返回当前 UTC ISO 时间字符串。"""
    return datetime.now(timezone.utc).isoformat()  # 返回 ISO 格式时间


def _known_words(db: Session) -> set[str]:  # 构建真实词表
    """从标准术语、运行术语与实例原名提取英文词表，用于 PDF 断词修复。"""
    vocab = set(COMMON_WORDS)  # 以高频虚词为基线
    for sql in ("SELECT label_en FROM term WHERE label_en IS NOT NULL",  # 运行术语
                "SELECT canonical_en FROM standard_term WHERE canonical_en IS NOT NULL",  # 标准术语
                "SELECT label_en FROM instance WHERE label_en IS NOT NULL"):  # 实例原名
        try:  # 兼容不同库版本中的字段差异
            for (val,) in db.execute(text(sql)).all():  # 遍历英文名称
                for w in re.findall(r"[A-Za-z]{2,}", str(val).lower()):  # 拆词
                    vocab.add(w)  # 收入词表
        except Exception:  # 字段缺失时跳过该来源，不阻断主流程
            continue  # 继续后续来源
    return vocab  # 返回真实词表


def _join_lines(prev: str, cur: str, vocab: set[str]) -> str:  # PDF 断词拼接
    """相邻行末/行首均非已知完整词时按断词直接拼接，避免 'penetratio n' 污染槽位。"""
    if not prev:  # 空前缀直接返回当前行
        return cur  # 返回当前行
    m_prev = re.search(r"([A-Za-z]+)-?$", prev)  # 行末英文片段
    m_cur = re.match(r"^([A-Za-z]+)", cur)  # 行首英文片段
    if m_prev and m_cur:  # 两端均为英文字母
        a, b = m_prev.group(1).lower(), m_cur.group(1).lower()  # 归一化
        if len(a) >= 3 and a not in vocab and b not in vocab:  # 双端均非完整词：判定为断词
            return prev[:m_prev.start()] + m_prev.group(1) + cur[len(m_cur.group(1)):]  # 无空格拼接
    return prev + " " + cur  # 正常词边界保留空格


def _repair_inline_splits(text: str, vocab: set[str]) -> str:  # 行内 PDF 断词修复
    """用零宽前瞻枚举所有相邻词边界，仅合并拼接后为词表内真实词的断词，不误并正常词组。"""
    fixes: list[tuple[int, int, str]] = []  # 待替换区间 (start, end, 合并词)
    for m in re.finditer(r"(?=\b([A-Za-z]{2,}) ([A-Za-z]{1,5})\b)", text):  # 枚举每个词边界
        left, right = m.group(1), m.group(2)  # 空格两侧片段
        joined = left + right  # 候选完整词
        if len(joined) >= 5 and joined.lower() in vocab and (left.lower() not in vocab or len(right) >= 3):
            # 前瞻位置到合并词末尾之间还包含 1 个空格，必须计入替换区间，否则词尾会残留重复字母
            fixes.append((m.start(), m.start() + len(joined) + 1, joined))  # 记录含空格的完整合并区间
    out, cursor = [], 0  # 顺序重建文本
    for start, end, word in fixes:  # 逐区间应用
        if start < cursor:  # 与已应用区间重叠则跳过
            continue  # 避免重复替换
        out.append(text[cursor:start])  # 保留未修改部分
        out.append(word)  # 写入合并后的完整词
        cursor = end  # 推进游标
    out.append(text[cursor:])  # 收尾文本
    return "".join(out)  # 返回修复文本


def reconstruct_passages(rows: list[dict], vocab: set[str] | None = None) -> list[tuple[dict, dict, str]]:  # 语段重组
    """把连续 PDF 行片段合并为不超过 800 字符的连贯语段，保留首尾段落锚点。"""
    vocab = vocab or set(COMMON_WORDS)  # 未提供词表时使用高频虚词基线
    passages: list[tuple[dict, dict, str]] = []  # 初始化语段列表
    buf = ""  # 当前缓冲文本（已经断词修复）
    first, last = None, None  # 首尾段落元数据
    for r in rows:  # 按 para_index 顺序遍历
        s = BULLET.sub("", (r["text"] or "").strip())  # 清除项目符号
        s = _repair_inline_splits(s, vocab)  # 修复 PDF 行内断词，不改证据段落原文
        if not s or NOISE.match(s):  # 命中噪声行
            if buf:  # 已有缓冲则先结算
                passages.append((first, last, buf))  # 落盘一个语段
                buf, first, last = "", None, None  # 重置缓冲
            continue  # 跳过噪声
        if not buf:  # 新语段起点
            first = r  # 记录首段
        buf = _join_lines(buf, s, vocab)  # 按真实词表修复 PDF 断词并拼接
        last = r  # 更新末段
        if len(buf) >= 320 and re.search(r"[.!?。；！？]\s*$", s):  # 句末且长度达标
            passages.append((first, last, buf))  # 结算语段
            buf, first, last = "", None, None  # 重置缓冲
        elif len(buf) >= 800:  # 超过长度上限
            passages.append((first, last, buf))  # 强制结算
            buf, first, last = "", None, None  # 重置缓冲
    if buf:  # 收尾缓冲
        passages.append((first, last, buf))  # 结算最后语段
    return passages  # 返回语段列表


def _instance_index(db: Session) -> dict[str, list[int]]:  # 构建实例对齐索引
    """以中文标准名与英文原名构建大小写不敏感的实例索引。"""
    idx: dict[str, list[int]] = {}  # 初始化索引
    rows = db.execute(text(  # 查询全部有效知识实例
        "SELECT id, label, label_en FROM instance WHERE deleted_at IS NULL"
    )).all()  # 取得实例行
    for iid, label, label_en in rows:  # 遍历实例
        for val in (label, label_en):  # 中文标准名与英文原名同时入索引
            key = (val or "").strip().lower()  # 归一化键
            if len(key) >= 3:  # 过滤过短词，避免误命中
                idx.setdefault(key, []).append(int(iid))  # 追加实例编号
    return idx  # 返回索引


def _aligned_instances(value: str, idx: dict[str, list[int]]) -> list[int]:  # 槽位实例对齐
    """把槽位原文片段挂接到既有知识实例，按最长匹配优先，最多 5 个。"""
    low = (value or "").lower()  # 归一化槽位文本
    hits: list[tuple[int, int]] = []  # 收集 (匹配长度, 实例编号)
    for key, ids in idx.items():  # 遍历全部已知名称
        if key in low:  # 名称在槽位中出现
            for iid in ids:  # 逐实例记录
                hits.append((len(key), iid))  # 记录匹配长度
    hits.sort(key=lambda x: -x[0])  # 最长匹配优先
    out: list[int] = []  # 去重结果
    for _, iid in hits:  # 遍历排序结果
        if iid not in out:  # 去重
            out.append(iid)  # 收录
        if len(out) >= 5:  # 上限保护
            break  # 停止
    return out  # 返回实例编号列表


# 扩展维度锚定模式表：逐字锚定，不改写原文
EXT_PATTERNS = (
    ("basis", BASIS_PAT), ("timing", TIMING_PAT), ("location", LOCATION_PAT),
    ("target", TARGET_PAT), ("means", MEANS_PAT), ("exceptions", CONSTRAINT_PAT),
    ("measure", MEASURE_PAT), ("command", COMMAND_PAT),
)


def extract_normative(sent: str) -> tuple[str | None, str]:  # 规范强度与极性
    """按主句最先出现的操作情态词判定强制/建议/许可/禁止四类强度与极性。

    禁止性从句（如 "should ... targets that may not be covered"）不推翻主句情态，
    因此取最早命中位置而非全局禁止优先，避免把建议性规定误判为禁止。
    """
    candidates = []  # 情态词候选（位置, 优先级, 强度）
    for pat, code, prio in ((PROHIBITION, "prohibitive", 0),  # 禁止
                            (MANDATORY, "mandatory", 1),  # 强制
                            (RECOMMENDED, "recommended", 2),  # 建议
                            (PERMISSIVE, "permissive", 3)):  # 许可
        m = pat.search(sent)  # 查找该情态首处命中
        if m:  # 命中
            candidates.append((m.start(), prio, code))  # 记录位置与优先级
    if not candidates:  # 无显式情态
        return None, "positive"  # 保持中性正面
    _, _, strength = min(candidates)  # 位置最靠前为主句情态，同位置按禁止优先
    return strength, ("negative" if strength == "prohibitive" else "positive")  # 返回强度与极性


def extract_slots(sent: str, idx: dict[str, list[int]]) -> dict:  # 全维度锚定抽取
    """在单个规定句中抽取五核心槽 + 八扩展维度；每个值均为原文逐字子串并挂接实例。"""
    s = HEADER_INLINE.sub(" ", sent)  # 去除匹配阶段的页眉干扰
    s = re.sub(r"\s+", " ", s).strip()  # 归一化空白
    out: dict[str, dict] = {}  # 初始化槽位字典

    def put(key: str, value: str) -> None:  # 写入单个槽位
        """校验逐字锚定后写入槽位详情与实例挂接。"""
        v = value.strip(" ,;:。")  # 清理首尾标点
        if not (3 <= len(v) <= 260) or v not in s:  # 非原文子串则丢弃
            return  # 拒绝非锚定值
        pos = s.find(v)  # 定位原文字符区间
        out[key] = {"label": ALL_SLOT_LABELS[key], "value": v,  # 槽位标签与原文值
                    "charStart": pos, "charEnd": pos + len(v),  # 字符区间
                    "instanceIds": _aligned_instances(v, idx)}  # 挂接既有实例

    m = SUBJECT.search(s[:200])  # 在句首区间识别执行主体
    if m:  # 命中主体
        put("subject", m.group(1) or m.group(2) or "")  # 写入主体槽
    eff_m = EFFECT.search(s)  # 识别效果从句
    cond_m = CONDITION.search(s)  # 识别条件从句
    mod_m = MODAL.search(s)  # 识别规范性情态词
    if mod_m:  # 存在规范性要求
        end = len(s)  # 默认截到句末
        for other in (eff_m, cond_m):  # 找出更早出现的从句起点
            if other and other.start() > mod_m.end():  # 避免自截断
                end = min(end, other.start())  # 收紧规范子句边界
        put("rule", s[mod_m.start():end])  # 写入规则槽
        tail = s[mod_m.end():end]  # 取情态词之后的谓词部分
        tv = TASK_VERB.search(tail)  # 定位行动动词
        if tv:  # 命中动词
            act = re.split(  # 截断到第一个介词或并列边界
                r"\b(?:in|on|at|for|with|by|from|to|under|during|when|if|where)\b|[,;:]",
                tail[tv.start():], maxsplit=1)[0]  # 取行动短语
            put("task", act)  # 写入任务槽
    else:  # 无显式情态词，保留行动短语
        tv = TASK_VERB.search(s)  # 定位行动动词
        if tv:  # 命中动词
            put("task", re.split(r"[.!?。；,]", s[tv.start():])[0])  # 写入任务槽
    if cond_m:  # 命中环境条件
        put("condition", re.split(r"[.!?。；]", s[cond_m.start():])[0])  # 写入环境槽
    if eff_m and eff_m.start() > (mod_m.end() if mod_m else 0):  # 命中预期效果
        put("effect", re.split(r"[.!?。；]", s[eff_m.start():])[0])  # 写入效果槽
    # M42 扩展维度：依据/时机/地域/对象/手段/约束例外/量化指标/指挥协同
    for key, pat in EXT_PATTERNS:  # 逐维度锚定
        m = pat.search(s)  # 匹配原文片段
        if m:  # 命中
            put(key, re.split(r"[.!?。；]", m.group(0))[0])  # 写入扩展槽
    return out  # 返回全部槽位详情


def _grade_of(slots: dict) -> str:  # 质量分级
    """按槽位完整度与规范性判定 A/B/C 三级。"""
    keys = set(slots) & set(SLOT_LABELS)  # 仅按五核心槽判定分级，扩展维度不抬高等级
    if len(keys) >= 4 and "subject" in keys and "rule" in keys:  # 主体+规则+两项补充
        return "A"  # A 级：可直接用于规定级问答
    if len(keys) >= 3 and "rule" in keys:  # 规则+两项
        return "B"  # B 级：规则清晰
    return "C"  # C 级：片段级条目，需人工复核


def _confidence_of(grade: str, slots: dict) -> float:  # 置信度计算
    """按分级与槽位覆盖计算规则锚定置信度，不引入模型臆测。"""
    base = {"A": 0.90, "B": 0.78, "C": 0.62}[grade]  # 分级基线
    bonus = 0.02 * sum(1 for k in slots if slots[k]["instanceIds"])  # 实例挂接加分
    return round(min(0.98, base + bonus), 2)  # 返回封顶置信度


def _dedup_hash(sent: str, doc_no: str | None) -> str:  # 去重指纹
    """按归一化规定句生成稳定指纹，跨重复文档去重。"""
    norm = re.sub(r"\W+", "", sent.lower())[:160]  # 归一化文本
    return hashlib.sha256(f"{doc_no or ''}|{norm}".encode("utf-8")).hexdigest()  # 生成指纹


def _evidence_of(first: dict, last: dict, sent: str) -> list[dict]:  # 证据锚点
    """生成可回溯到原文段落与页码的证据数组。"""
    return [{"paragraphId": int(first["id"]), "pageNo": first["page_no"],  # 首段锚点
             "endParagraphId": int(last["id"]), "endPageNo": last["page_no"],  # 末段锚点
             "quote": sent[:600], "charStart": first["char_start"], "charEnd": last["char_end"]}]  # 引文与偏移


def build_for_document(db: Session, *, document_id: int, version_id: int | None = None,
                       user_id: int, user_name: str, max_clearance: int = 5,
                       audit: bool = True) -> dict:  # 单文档条目构建
    """从真实段落构建某文档的条令知识条目；幂等重建，不产生演示数据。"""
    doc = db.execute(text(  # 校验文档存在与密级
        "SELECT id,title,doc_no,classification FROM document WHERE id=:id AND deleted_at IS NULL"),
        {"id": document_id}).mappings().first()  # 读取文档
    if not doc:  # 文档不存在或已软删
        raise NotFoundError("文档不存在")  # 明确拒绝
    if int(doc["classification"] or 0) > max_clearance:  # 密级校验
        from app.core.errors import ForbiddenError  # 引入权限异常
        raise ForbiddenError("密级超出权限")  # 明确拒绝
    ver = db.execute(text(  # 定位段落版本
        "SELECT id FROM document_version WHERE document_id=:d "
        "ORDER BY (CASE WHEN id=:v THEN 0 ELSE 1 END), version_no DESC, id DESC LIMIT 1"),
        {"d": document_id, "v": version_id or -1}).mappings().first()  # 读取版本
    if not ver:  # 版本缺失
        raise NotFoundError("文档无版本，无法构建条令知识条目")  # 明确拒绝
    vid = int(ver["id"])  # 规范化版本编号
    rows = db.execute(text(  # 读取真实段落
        "SELECT id,para_index,page_no,char_start,char_end,text FROM paragraph "
        "WHERE version_id=:v ORDER BY para_index"), {"v": vid}).mappings().all()  # 取得段落行
    idx = _instance_index(db)  # 构建实例对齐索引
    vocab = _known_words(db)  # 构建真实英文词表，供 PDF 断词修复
    now = _now()  # 当前时间
    db.execute(text("DELETE FROM doctrine_statement WHERE document_id=:d"),  # 幂等重建该文档条目
               {"d": document_id})  # 绑定文档
    seen: set[str] = set()  # 句级去重集合
    seen_hash: set[str] = {r[0] for r in db.execute(text(  # 预载其他文档已有指纹，跨文档去重
        "SELECT dedup_hash FROM doctrine_statement WHERE document_id<>:d"),  # 排除当前文档
        {"d": document_id}).all()}  # 写入全局指纹集合
    grades: Counter = Counter()  # 分级统计
    slot_hits: Counter = Counter()  # 槽位覆盖统计
    inserted = 0  # 入库计数
    for first, last, passage in reconstruct_passages([dict(r) for r in rows], vocab):  # 遍历语段
        for sent in SENT_SPLIT.split(passage):  # 拆句
            sent = re.sub(r"\s+", " ", sent).strip()  # 归一化空白
            if not (70 <= len(sent) <= 620):  # 长度过滤
                continue  # 跳过异常句
            if NOISE_SENT.search(sent):  # 清单/页眉噪声句不构成条令规定
                continue  # 跳过
            if not (MODAL.search(sent) and TASK_VERB.search(sent)):  # 规范性过滤
                continue  # 非规定句跳过
            slots = extract_slots(sent, idx)  # 全维度锚定抽取
            core = {k: v for k, v in slots.items() if k in SLOT_LABELS}  # 五核心槽
            ext = {k: v for k, v in slots.items() if k in EXTENDED_LABELS}  # 八扩展维度
            if not (("rule" in core or "task" in core) and len(core) >= 2):  # 质量门
                continue  # 槽位不足跳过
            strength, polarity = extract_normative(sent)  # 规范强度与极性
            key = re.sub(r"\W+", "", sent.lower())[:140]  # 句级归一化键
            if key in seen:  # 同文档内去重
                continue  # 跳过重复句
            seen.add(key)  # 记录指纹
            dh = _dedup_hash(sent, doc["doc_no"])  # 全局去重指纹
            if dh in seen_hash:  # 跨文档重复（如 doc2/doc3 同源）跳过
                continue  # 去重
            seen_hash.add(dh)  # 记录全局指纹
            grade = _grade_of(core)  # 质量分级
            grades[grade] += 1  # 累计分级
            for k in slots:  # 遍历槽位
                slot_hits[k] += 1  # 累计槽位覆盖
            inst_ids = sorted({iid for s in slots.values() for iid in s["instanceIds"]})  # 聚合实例
            onto_ids = _ontology_ids_for_instances(db, inst_ids)  # 反查本体节点
            evidence = _evidence_of(first, last, sent)  # 证据锚点
            db.execute(text(  # 写入条令知识条目
                "INSERT OR IGNORE INTO doctrine_statement ("
                "document_id,version_id,dedup_hash,statement_text,subject,task,rule,condition,effect,"
                "normative_strength,polarity,basis,timing,location,target,means,exceptions,measure,command,"
                "slots_json,extended_json,evidence_json,instance_ids_json,ontology_node_ids_json,"
                "doc_no,document_title,page_no,paragraph_id,grade,confidence,status,source_channel,"
                "created_at,updated_at) VALUES ("
                ":doc,:vid,:dh,:text,:subject,:task,:rule,:condition,:effect,"
                ":strength,:polarity,:basis,:timing,:location,:target,:means,:exceptions,:measure,:command,"
                ":slots,:ext,:evidence,:inst,:onto,:docno,:doctitle,:page,:para,:grade,:conf,:status,:channel,"
                ":now,:now)"),
                {"doc": document_id, "vid": vid, "dh": dh, "text": sent,  # 基础归属
                 "subject": (core.get("subject") or {}).get("value"),  # 主体
                 "task": (core.get("task") or {}).get("value"),  # 任务
                 "rule": (core.get("rule") or {}).get("value"),  # 规则
                 "condition": (core.get("condition") or {}).get("value"),  # 环境
                 "effect": (core.get("effect") or {}).get("value"),  # 效果
                 "strength": strength, "polarity": polarity,  # 规范强度与极性
                 **{k: (ext.get(k) or {}).get("value") for k in EXTENDED_LABELS},  # 八扩展维度列
                 "slots": json.dumps(core, ensure_ascii=False),  # 五核心槽详情
                 "ext": json.dumps(ext, ensure_ascii=False),  # 扩展维度详情
                 "evidence": json.dumps(evidence, ensure_ascii=False),  # 证据锚点
                 "inst": json.dumps(inst_ids),  # 关联实例
                 "onto": json.dumps(onto_ids),  # 关联本体
                 "docno": doc["doc_no"], "doctitle": doc["title"],  # 文号与标题
                 "page": first["page_no"], "para": int(first["id"]),  # 页码与段落
                 "grade": grade, "conf": _confidence_of(grade, slots),  # 分级与置信度
                 "status": "auto", "channel": "rule_anchor", "now": now})  # 状态与通道
            inserted += 1  # 累计入库
    rel_stats = build_statement_relations(db)  # 按真实证据构建规定条目间语义关系
    result = {"documentId": document_id, "versionId": vid, "count": inserted,  # 汇总结果
              "relations": rel_stats,  # 条目间语义关系统计
              "grades": dict(grades), "slotCoverage": dict(slot_hits),  # 分级与槽位统计
              "paragraphCount": len(rows)}  # 段落基数
    if audit:  # 需要审计时
        audit_service.record(db, user_id, user_name, "doctrine_statement_build",  # 动作
                             "document", resource_id=str(document_id), after=result,  # 对象与结果
                             clearance=int(doc["classification"] or 0))  # 密级
    db.commit()  # 提交事务
    return result  # 返回结果


def build_statement_relations(db: Session) -> dict:  # 规定条目间语义关系
    """以文号依据、共同实例与原文包含关系构建规定条目间真实关系，不臆造冲突。

    关系类型：references（依据引用）/refines（同文档细化）/related（共享≥2实例相关）。
    每条关系均记录可追溯 source_ref；全量重建幂等，供语义网规定级视图使用。
    """
    rows = db.execute(text(  # 读取全部有效规定条目
        "SELECT id,document_id,doc_no,basis,rule,statement_text,instance_ids_json "
        "FROM doctrine_statement WHERE deleted_at IS NULL"
    )).mappings().all()  # 取得条目
    items: list[dict] = []  # 规范化条目列表
    by_docno: dict[str, list[int]] = defaultdict(list)  # 文号 → 条目编号
    by_instance: dict[int, list[int]] = defaultdict(list)  # 实例 → 条目编号
    for r in rows:  # 逐条处理
        d = dict(r)  # 字典化
        try:  # 容错解析实例集合
            d["inst"] = set(json.loads(d["instance_ids_json"] or "[]"))  # 实例编号集合
        except (TypeError, ValueError):  # 非法 JSON
            d["inst"] = set()  # 空集合兜底
        items.append(d)  # 收录
        if d["doc_no"]:  # 文号有效
            by_docno[str(d["doc_no"]).strip().upper()].append(int(d["id"]))  # 登记文号
        for iid in d["inst"]:  # 逐实例登记
            if len(by_instance[int(iid)]) < 40:  # 抑制枢纽实例组合爆炸
                by_instance[int(iid)].append(int(d["id"]))  # 登记倒排
    by_id = {int(d["id"]): d for d in items}  # 编号索引
    found: dict[tuple[int, int, str], tuple] = {}  # 去重关系字典
    # 1) 依据引用：条目 basis 明确引用另一份在库条令的文号
    for d in items:  # 遍历条目
        basis = (d["basis"] or "").upper()  # 依据原文
        if not basis:  # 无依据直接跳过
            continue  # 下一条目
        for docno, tids in by_docno.items():  # 遍历在库文号
            if docno in basis:  # 依据明确命中该文号
                for tid in tids:  # 逐目标条目
                    if tid != d["id"] and by_id[tid]["document_id"] != d["document_id"]:  # 跨文档
                        found.setdefault((int(d["id"]), tid, "references"),  # 引用关系
                                         (int(d["id"]), tid, "references", f"basis:{docno}", 0.9))
    # 2) 共同实例：按倒排索引枚举候选对，避免 O(N²) 全量比对
    pair_hits: dict[tuple[int, int], list[int]] = defaultdict(list)  # 条目对 → 共享实例
    for iid, sids in by_instance.items():  # 遍历实例倒排
        if len(sids) < 2:  # 单例不构成关系
            continue  # 跳过
        for i, a in enumerate(sids):  # 枚举条目对
            for b in sids[i + 1:]:  # 后半段配对
                key = (a, b) if a < b else (b, a)  # 稳定键
                if len(pair_hits[key]) < 12:  # 单对最多记录 12 个共享实例
                    pair_hits[key].append(iid)  # 记录共享实例
    for (a, b), shared in pair_hits.items():  # 遍历共享实例对
        da, db_ = by_id[a], by_id[b]  # 两端条目
        if len(shared) < 2:  # 少于 2 个共享实例不立关系
            continue  # 跳过
        code = "related"  # 默认相关关系
        src, tgt = a, b  # 默认方向按编号顺序
        conf = 0.75  # 共享实例置信度
        if da["document_id"] == db_["document_id"]:  # 同文档
            ra, rb = (da["rule"] or ""), (db_["rule"] or "")  # 规则原文
            if ra and rb and (ra in rb or rb in ra):  # 规则逐字包含：短句细化长句
                code = "refines"  # 细化关系
                src, tgt = (a, b) if len(ra) <= len(rb) else (b, a)  # 短句指向长句
                conf = 0.85  # 包含关系更高置信度
        found.setdefault((src, tgt, code),  # 去重写入
                         (src, tgt, code, f"shared_instance:{min(shared)}", conf))  # 证据锚点
    # 3) 按起点限制扇出，优先保留依据引用与细化关系
    by_src: dict[int, list[tuple]] = defaultdict(list)  # 起点 → 候选关系
    priority = {"references": 0, "refines": 1, "related": 2}  # 关系优先级
    for rel in found.values():  # 遍历关系
        by_src[rel[0]].append(rel)  # 归组
    keep: list[tuple] = []  # 最终保留关系
    for s, rels in by_src.items():  # 逐起点
        rels.sort(key=lambda r: (priority.get(r[2], 9), -r[4]))  # 按置信与优先级排序
        keep.extend(rels[:6])  # 限制单条规定最多 6 条出边
    db.execute(text("DELETE FROM statement_relation"))  # 幂等重建
    ts = _now()  # 统一时间戳
    counts: Counter = Counter()  # 分类统计
    for a, b, code, ref, conf in keep:  # 写入关系
        db.execute(text(  # 插入真实关系
            "INSERT OR IGNORE INTO statement_relation"
            "(source_id,target_id,relation_code,source_ref,confidence,created_at) "
            "VALUES(:s,:t,:c,:r,:cf,:ts)"
        ), {"s": a, "t": b, "c": code, "r": ref, "cf": conf, "ts": ts})  # 绑定参数
        counts[code] += 1  # 累计
    return {"total": len(keep), "byCode": dict(counts)}  # 返回真实统计


def _ontology_ids_for_instances(db: Session, inst_ids: list[int]) -> list[int]:  # 反查本体节点
    """按关联知识实例反查本体节点编号，供图谱下钻。"""
    if not inst_ids:  # 无实例直接返回
        return []  # 空集合
    marks = ",".join(str(int(i)) for i in inst_ids)  # 构造安全 ID 列表
    rows = db.execute(text(  # 查询实例对应的本体锚点
        f"SELECT DISTINCT ontology_node_id FROM instance WHERE id IN ({marks}) "
        "AND ontology_node_id IS NOT NULL"  # 排除空锚点
    )).all()  # 取得结果
    return [int(r[0]) for r in rows]  # 返回本体编号集合


def build_all(db: Session, *, user_id: int, user_name: str,
              max_clearance: int = 5, audit: bool = False) -> dict:  # 全库构建
    """对所有有效文档执行条目构建，返回真实汇总。"""
    docs = db.execute(text(  # 查询有效文档
        "SELECT id FROM document WHERE deleted_at IS NULL AND classification<=:mc ORDER BY id"),
        {"mc": max_clearance}).all()  # 取得文档列表
    total, by_doc = 0, []  # 汇总计数
    for (did,) in docs:  # 逐文档构建
        r = build_for_document(db, document_id=int(did),  # 构建条目
                               user_id=user_id, user_name=user_name,  # 操作人
                               max_clearance=max_clearance, audit=audit)  # 权限与审计
        total += r["count"]  # 累加
        by_doc.append({"documentId": int(did), "count": r["count"]})  # 记录分文档统计
    return {"total": total, "documents": by_doc}  # 返回全库结果


def _row_to_dto(r) -> dict:  # 行转 DTO
    """把数据库映射行转换为前端可用的条令知识条目 DTO。"""
    raw_row = dict(r)  # 转为字典（数据库列为 snake_case）
    rename = {"document_id": "documentId", "version_id": "versionId",  # 列名到前端驼峰映射
              "dedup_hash": "dedupHash", "statement_text": "statementText",  # 规定句原文
              "doc_no": "docNo", "document_title": "documentTitle",  # 文号与标题
              "page_no": "pageNo", "paragraph_id": "paragraphId",  # 页码与段落
              "source_channel": "sourceChannel", "created_at": "createdAt",  # 通道与时间
              "normative_strength": "normativeStrength",  # 规范强度
              "updated_at": "updatedAt", "deleted_at": "deletedAt"}  # 更新时间与软删
    d = {rename.get(k, k): v for k, v in raw_row.items()}  # 统一驼峰字段
    for col, key in (("slots_json", "slots"), ("extended_json", "extended"),  # 核心槽与扩展维度详情
                     ("evidence_json", "evidence"),  # 列名到字段名映射
                     ("instance_ids_json", "instanceIds"),  # 关联实例
                     ("ontology_node_ids_json", "ontologyNodeIds")):  # 关联本体
        raw = d.pop(col, None)  # 取出原始串
        try:  # 容错解析
            d[key] = json.loads(raw) if raw else ({} if key == "slots" else [])  # 解析结果
        except (TypeError, ValueError):  # 异常 JSON
            d[key] = {} if key == "slots" else []  # 空值兜底
    return d  # 返回 DTO


def get(db: Session, statement_id: int) -> dict:  # 条目详情
    """按编号读取单条条令知识条目，缺失返回 404。"""
    row = db.execute(text(  # 查询条目
        "SELECT * FROM doctrine_statement WHERE id=:id AND deleted_at IS NULL"),
        {"id": statement_id}).mappings().first()  # 读取单行
    if not row:  # 不存在
        raise NotFoundError("条令知识条目不存在")  # 明确拒绝
    return _row_to_dto(row)  # 返回 DTO


_BILINGUAL_CACHE: dict[str, list[tuple[str, str]]] = {}  # 中英术语桥接缓存


def _bilingual_pairs(db: Session) -> list[tuple[str, str]]:  # 载入中英实例对
    """按库规模缓存有效实例的中文标准名与英文原名，避免每次检索全表扫描。"""
    rows = db.execute(text(  # 查询全部有效实例的双语名称
        "SELECT COUNT(*), COALESCE(MAX(id),0) FROM instance WHERE deleted_at IS NULL")).one()  # 规模指纹
    key = f"{rows[0]}:{rows[1]}"  # 缓存键
    if key not in _BILINGUAL_CACHE:  # 缓存失效
        pairs = db.execute(text(  # 加载双语名称对
            "SELECT DISTINCT label, label_en FROM instance "
            "WHERE deleted_at IS NULL AND label_en IS NOT NULL AND label IS NOT NULL")).all()  # 取得结果
        _BILINGUAL_CACHE.clear()  # 清理旧缓存
        _BILINGUAL_CACHE[key] = [(str(a), str(b)) for a, b in pairs]  # 写入新缓存
    return _BILINGUAL_CACHE[key]  # 返回缓存


def _bilingual_variants(db: Session, val: str) -> list[str]:  # 中英术语桥接
    """把中文查询词经既有实例双语名称映射为英文原名，保证可检索英文条令原文。"""
    v = (val or "").strip()  # 清理输入
    if not v:  # 空值直接返回
        return []  # 空集合
    out = [v]  # 保留原始查询词
    low = v.lower()  # 归一化
    ngrams = {low[i:i + 2] for i in range(max(0, len(low) - 1))}  # 二元切片，支持模糊术语命中
    scored: list[tuple[int, str]] = []  # 收集 (重合强度, 英文原名)
    for zh, en in _bilingual_pairs(db):  # 遍历中英术语对
        zl = zh.lower()  # 归一化中文名
        if zl in low or low in zl:  # 双向包含
            score = min(len(zl), len(low)) * 10  # 直接命中最高权重
        else:  # 片段重合
            score = sum(2 for g in ngrams if len(g.strip()) == 2 and g in zl)  # 统计二元重合
        if score >= 4 and en and en not in out:  # 达到重合阈值且英文有效
            scored.append((score, en.strip()))  # 记录候选
    scored.sort(key=lambda x: -x[0])  # 重合强度排序
    for _, en in scored[:8]:  # 取前 8 个高相关英文原名
        if en not in out:  # 去重
            out.append(en)  # 追加变体
    return out[:10]  # 返回变体列表


# 可检索扩展维度白名单：既覆盖八项文本维度，也覆盖规范强度与极性
FILTER_COLUMNS = set(EXTENDED_LABELS) | {"normative_strength", "polarity"}
EXACT_COLUMNS = {"normative_strength", "polarity"}  # 精确匹配列


def _where_and_params(db: Session, *, subject: str | None = None, task: str | None = None,  # 结构化条件
                      rule: str | None = None, condition: str | None = None,
                      effect: str | None = None, doc_no: str | None = None,
                      keyword: str | None = None, grade: str | None = None,
                      status: str | None = None, instance_id: int | None = None,
                      max_clearance: int = 5, **extended: str | None) -> tuple[str, dict]:  # 构造 WHERE
    """把结构化筛选条件转换为安全参数化 SQL WHERE 子句（含扩展维度白名单）。"""
    clauses = ["s.deleted_at IS NULL", "d.classification<=:mc"]  # 基础过滤：未删除且在密级内
    params: dict = {"mc": max_clearance}  # 参数字典
    for col, val in (("subject", subject), ("task", task), ("rule", rule),  # 五槽 LIKE 过滤
                     ("condition", condition), ("effect", effect)):  # 环境/效果
        if val and str(val).strip():  # 非空条件
            variants = _bilingual_variants(db, str(val))  # 中英术语桥接
            sub = []  # OR 分支集合
            for i, v in enumerate(variants):  # 逐变体生成参数
                pname = f"{col}_{i}"  # 唯一参数名
                sub.append(f"LOWER(s.{col}) LIKE :{pname}")  # 大小写不敏感匹配
                params[pname] = f"%{v.strip().lower()}%"  # 绑定参数
            clauses.append("(" + " OR ".join(sub) + ")")  # 合并变体条件
    for col, val in extended.items():  # M42 扩展维度过滤
        if col not in FILTER_COLUMNS or not val or not str(val).strip():  # 白名单与非空校验
            continue  # 忽略非法或空条件
        pname = f"ext_{col}"  # 唯一参数名
        if col in EXACT_COLUMNS:  # 规范强度/极性精确匹配
            clauses.append(f"s.{col}=:{pname}")  # 精确条件
            params[pname] = str(val).strip().lower()  # 绑定参数
        else:  # 文本维度经中英桥接模糊匹配
            variants = _bilingual_variants(db, str(val))  # 中英术语桥接
            sub = []  # OR 分支集合
            for i, v in enumerate(variants):  # 逐变体生成参数
                sp = f"{pname}_{i}"  # 唯一参数名
                sub.append(f"LOWER(s.{col}) LIKE :{sp}")  # 大小写不敏感匹配
                params[sp] = f"%{v.strip().lower()}%"  # 绑定参数
            clauses.append("(" + " OR ".join(sub) + ")")  # 合并变体条件
    if doc_no and str(doc_no).strip():  # 文号过滤
        clauses.append("LOWER(COALESCE(s.doc_no,'')) LIKE :docno")  # 匹配文号
        params["docno"] = f"%{str(doc_no).strip().lower()}%"  # 绑定参数
    if keyword and str(keyword).strip():  # 全文关键词
        variants = _bilingual_variants(db, str(keyword))  # 中英术语桥接
        sub = []  # OR 分支集合
        for i, v in enumerate(variants):  # 逐变体生成参数
            pname = f"kw_{i}"  # 唯一参数名
            sub.append(f"LOWER(s.statement_text) LIKE :{pname}")  # 匹配规定句原文
            params[pname] = f"%{v.strip().lower()}%"  # 绑定参数
        clauses.append("(" + " OR ".join(sub) + ")")  # 合并变体条件
    if grade and str(grade).strip():  # 质量等级
        clauses.append("s.grade=:grade")  # 精确匹配
        params["grade"] = str(grade).strip().upper()  # 绑定参数
    if status and str(status).strip():  # 复核状态
        clauses.append("s.status=:status")  # 精确匹配
        params["status"] = str(status).strip()  # 绑定参数
    if instance_id:  # 实例反查：该实例参与的规定条目
        clauses.append("EXISTS (SELECT 1 FROM json_each(s.instance_ids_json) WHERE value=:iid)")  # JSON 数组成员判定
        params["iid"] = int(instance_id)  # 绑定实例编号
    return " AND ".join(clauses), params  # 返回子句与参数


def query(db: Session, *, subject: str | None = None, task: str | None = None,  # 结构化检索
          rule: str | None = None, condition: str | None = None,
          effect: str | None = None, doc_no: str | None = None,
          keyword: str | None = None, grade: str | None = None,
          status: str | None = None, instance_id: int | None = None,
          max_clearance: int = 5, page: int = 1, limit: int = 20,
          **extended: str | None) -> dict:  # 返回值与统计
    """按五核心槽、八扩展维度与文档条件检索真实条令知识条目。"""
    where, params = _where_and_params(db,  # 构造条件（含中英术语桥接）
        subject=subject, task=task, rule=rule, condition=condition,  # 五槽
        effect=effect, doc_no=doc_no, keyword=keyword, grade=grade,  # 效果与文号
        status=status, instance_id=instance_id, max_clearance=max_clearance,  # 状态与权限
        **extended)  # 扩展维度
    base = ("FROM doctrine_statement s LEFT JOIN document d ON d.id=s.document_id "  # 表连接
            f"WHERE {where}")  # 拼接条件
    total = int(db.execute(text(f"SELECT COUNT(*) {base}"), params).scalar_one())  # 统计总数
    lim = max(1, min(int(limit), 100))  # 分页上限保护
    off = max(0, (int(page) - 1) * lim)  # 计算偏移
    rows = db.execute(text(  # 按等级和页码排序
        f"SELECT s.* {base} ORDER BY CASE s.grade WHEN 'A' THEN 0 WHEN 'B' THEN 1 ELSE 2 END, "
        "s.document_id, s.page_no, s.id LIMIT :lim OFFSET :off"),
        {**params, "lim": lim, "off": off}).mappings().all()  # 取得结果
    fac = db.execute(text(  # 全局质量分级统计
        "SELECT grade, COUNT(*) FROM doctrine_statement WHERE deleted_at IS NULL GROUP BY grade")
    ).all()  # 取得分级分布
    return {"total": total, "page": int(page), "limit": lim,  # 返回分页与总数
            "gradeSummary": {k: int(v) for k, v in fac},  # 分级统计
            "items": [_row_to_dto(r) for r in rows]}  # 条目列表


INTERROGATIVE = re.compile(r"^(?:什么|哪些|哪个|怎样|如何|怎么|是否|何时|何地|哪|多少|哪儿|什么样|怎样的|什么条件|什么环境|什么规则|什么任务|什么效果)$")


def _clean_slot(val: str | None) -> str | None:  # 过滤疑问占位词
    """仅保留用户实际给定的约束值，疑问词（如"什么规则"）视为待查询而非筛选条件。"""
    v = (val or "").strip(" ，,。？?、：:")  # 清理首尾标点
    if len(v) < 2 or INTERROGATIVE.match(v):  # 过短或纯疑问词
        return None  # 不作为筛选条件
    return v  # 返回具体约束值


def parse_question(question: str) -> dict:  # 自然语言问题解析
    """把"某装备执行什么任务、遵循什么规则、在什么环境下达成什么效果"解析为槽位筛选。"""
    q = (question or "").strip()  # 归一化问题
    out: dict = {"subject": None, "task": None, "rule": None, "condition": None,  # 初始化槽位
                 "effect": None, "doc_no": None, "keyword": None}  # 文号与关键词
    # M42：禁止性/强制性/依据/地域/对象/手段/约束例外等扩展问法
    if re.search(r"不得|禁止|不允许|严禁|不能|不可", q):  # 禁止性问法
        out["normative_strength"] = "prohibitive"  # 精确检索禁止性规定
    elif re.search(r"必须|应当|强制", q):  # 强制性问法
        out["normative_strength"] = "mandatory"  # 精确检索强制性规定
    elif re.search(r"建议|宜", q):  # 建议性问法
        out["normative_strength"] = "recommended"  # 检索建议性规定
    m = re.search(r"(?:依据|根据|按照)\s*([A-Z]{2,6}\s*[\d\-.]+|[\u4e00-\u9fffA-Za-z0-9 \-]{2,24}?(?:条令|教范|规定))", q, re.I)
    if m:  # 明确依据
        out["basis"] = _clean_slot(m.group(1))  # 依据维度
    m = re.search(r"(?:在|处于)\s*([\u4e00-\u9fffA-Za-z0-9 \-]{2,24}?)(?:地域|地形|区域|地带|战场)", q)
    if m:  # 明确地域
        out["location"] = _clean_slot(m.group(1))  # 空间地域维度
    m = re.search(r"\b(?:ATP|ADRP|JP|FM|AR|TC)\s*[\d\-.]+\b", q, re.I)  # 识别条令文号
    if m:  # 命中文号
        out["doc_no"] = m.group(0).strip()  # 写入文号条件
    suffix = (r"(?:装甲车|车辆|坦克|火炮|飞机|直升机|系统|装备|旅|营|连|排|班|分队|部队|"
              r"指挥员|单位|步兵|骑兵|火力|航空|"
              r"vehicle|vehicles|tank|tanks|battalion|brigade|company|platoon|team|"
              r"system|systems|weapon|weapons|aircraft|artillery|infantry|cavalry|"
              r"commander|unit|units|force|forces)")
    # 主体：从"X 装备/系统/旅/营/连/排/部队/指挥员 执行/遵循/需要/在..."提取
    m = re.search(r"([\u4e00-\u9fffA-Za-z0-9\- ]{2,40}?" + suffix + r")"
                  r"\s*(?:执行|遂行|实施|使用|需要|遵循|应当|必须|在|如何|怎么|什么)", q, re.I)  # 主体片段
    if m:  # 命中主体
        out["subject"] = _clean_slot(m.group(1))  # 写入主体条件
    # 任务：从"执行/遂行/实施 X 任务/行动/作战/侦察"提取
    m = re.search(r"(?:执行|遂行|实施|开展|进行)\s*([\u4e00-\u9fffA-Za-z0-9 \-]{2,30}?)(?:任务|行动|作战|侦察|训练|保障|时|需要|遵循|，|,|。|$)", q)  # 任务片段
    if m:  # 命中任务
        out["task"] = _clean_slot(m.group(1))  # 写入任务条件
    # 规则：明确要求规则/原则/约束的片段
    m = re.search(r"(?:遵循|遵守|按照|依据)\s*([\u4e00-\u9fffA-Za-z0-9 \-]{2,30}?)(?:规则|原则|约束|规定|程序|，|,|。|$)", q)  # 规则片段
    if m:  # 命中具体规则
        out["rule"] = _clean_slot(m.group(1))  # 写入规则条件
    # 环境：明确要求环境条件
    m = re.search(r"(?:在|处于)\s*([\u4e00-\u9fffA-Za-z0-9 \-]{2,30}?)(?:环境|条件|情况|地域|地形|天气|下|时)", q)  # 环境片段
    if m:  # 命中具体环境
        out["condition"] = _clean_slot(m.group(1))  # 写入环境条件
    # 效果：明确要求预期效果
    m = re.search(r"(?:达成|实现|达到|确保)\s*([\u4e00-\u9fffA-Za-z0-9 \-]{2,30}?)(?:效果|目的|目标|，|,|。|$)", q)  # 效果片段
    if m:  # 命中具体效果
        out["effect"] = _clean_slot(m.group(1))  # 写入效果条件
    # 若未解析到任何具体槽位，用去疑问词后的核心关键词检索原文
    if not any(v for k, v in out.items() if k != "doc_no"):  # 无可筛选槽位
        kw = re.sub(r"(什么|哪些|如何|怎么|请问|？|\?|的|了|吗|呢|需要|遵循|规定|条令|应当|必须|在)", " ", q)  # 去除疑问词
        out["keyword"] = " ".join(kw.split())[:40] or None  # 写入关键词
    return out  # 返回解析结果


def query_from_question(db: Session, question: str, *, max_clearance: int = 5,  # 自然语言检索
                        limit: int = 12) -> dict:  # 返回解析条件与条目
    """按自然语言问题检索规定级条目；解析过严时逐级放宽，保证不误报空结果。"""
    parsed = parse_question(question)  # 解析问题
    res = query(db, max_clearance=max_clearance, limit=limit, **parsed)  # 首轮严格检索
    if res["total"] > 0:  # 命中即返回
        return {"parsed": parsed, "total": res["total"], "items": res["items"],  # 返回结果
                "relaxed": False, "gradeSummary": res["gradeSummary"]}  # 未放宽
    # 无具体槽位时，从问题中剔除疑问词提取核心关键词（经中英桥接检索）
    if not parsed.get("keyword"):  # 尚无关键词
        stop = re.compile(r"(什么|哪些|如何|怎么|怎样|请问|？|\?|的|了|吗|呢|需要|遵循|规定|条令|"
                          r"应当|必须|在|执行|达成|实现|达到|确保|以及|和|与|并|下|时|环境|条件|效果|规则|任务)")
        kw = " ".join(stop.sub(" ", question).split())[:40]  # 去停用词
        parsed["keyword"] = kw or None  # 写入核心关键词
    # 逐级放宽：先保留主体/文号，再退化为关键词，始终只返回真实条目
    for keys in (("subject", "doc_no", "normative_strength"), ("subject", "doc_no"), ("doc_no",), ("keyword",)):  # 放宽策略
        loose = {k: parsed[k] for k in keys if parsed.get(k)}  # 保留条件
        if not loose:  # 无可用条件
            continue  # 下一档
        res = query(db, max_clearance=max_clearance, limit=limit, **loose)  # 放宽检索
        if res["total"] > 0:  # 命中
            return {"parsed": loose, "total": res["total"], "items": res["items"],  # 返回结果
                    "relaxed": True, "gradeSummary": res["gradeSummary"]}  # 标记已放宽
    return {"parsed": parsed, "total": 0, "items": [], "relaxed": False,  # 明确空态
            "gradeSummary": res["gradeSummary"]}  # 分级统计


def update(db: Session, *, statement_id: int, user_id: int, user_name: str,  # 人工修订与确认
           subject: str | None = None, task: str | None = None, rule: str | None = None,
           condition: str | None = None, effect: str | None = None,
           status: str | None = None, **extended: str | None) -> dict:  # 返回更新后条目
    """人工修订五核心槽、八扩展维度或确认状态；保留原文证据锚点并写审计。"""
    row = db.execute(text(  # 读取条目
        "SELECT * FROM doctrine_statement WHERE id=:id AND deleted_at IS NULL"),
        {"id": statement_id}).mappings().first()  # 取得单行
    if not row:  # 不存在
        raise NotFoundError("条令知识条目不存在")  # 明确拒绝
    if status and status not in ("auto", "confirmed", "edited", "disabled"):  # 状态白名单
        raise BadRequestError("不支持的条目状态")  # 明确拒绝
    slots = json.loads(row["slots_json"] or "{}")  # 读取核心槽详情
    ext = json.loads(row["extended_json"] or "{}")  # 读取扩展维度详情
    columns: dict = {"updated_at": _now()}  # 更新字段
    idx = None  # 实例对齐索引按需构建
    core_vals = {"subject": subject, "task": task, "rule": rule,  # 核心槽修订值
                 "condition": condition, "effect": effect}
    for key, val in core_vals.items():  # 逐核心槽处理
        if val is None:  # 未传入
            continue  # 跳过
        if idx is None:  # 延迟构建索引
            idx = _instance_index(db)  # 构建实例索引
        v = str(val).strip()  # 清理输入
        if v:  # 非空值
            columns[key] = v  # 写入列
            pos = (row["statement_text"] or "").find(v)  # 校验原文锚定
            slots[key] = {"label": SLOT_LABELS[key], "value": v,  # 同步槽位详情
                          "charStart": pos, "charEnd": pos + len(v) if pos >= 0 else None,
                          "instanceIds": _aligned_instances(v, idx)}  # 重挂接实例
        else:  # 清空槽位
            columns[key] = None  # 置空列
            slots.pop(key, None)  # 移除槽位详情
    for key, val in extended.items():  # 扩展维度与强度/极性修订
        if key not in FILTER_COLUMNS or val is None:  # 白名单与非空校验
            continue  # 跳过
        v = str(val).strip()  # 清理输入
        if key in EXACT_COLUMNS:  # 强度/极性不需逐字锚定
            if v:  # 非空
                columns[key] = v  # 写入精确列
            continue  # 进入下一字段
        if idx is None:  # 延迟构建索引
            idx = _instance_index(db)  # 构建实例索引
        if v:  # 非空值
            columns[key] = v  # 写入列
            pos = (row["statement_text"] or "").find(v)  # 校验原文锚定
            ext[key] = {"label": EXTENDED_LABELS[key], "value": v,  # 同步扩展槽详情
                        "charStart": pos, "charEnd": pos + len(v) if pos >= 0 else None,
                        "instanceIds": _aligned_instances(v, idx)}  # 重挂接实例
        else:  # 清空扩展维度
            columns[key] = None  # 置空列
            ext.pop(key, None)  # 移除详情
    if status:  # 状态变更
        columns["status"] = status  # 写入状态
    elif any(k in columns for k in ALL_SLOT_LABELS):  # 槽位修订自动置 edited
        columns["status"] = "edited"  # 标记已修订
    columns["slots_json"] = json.dumps(slots, ensure_ascii=False)  # 写回核心槽位
    columns["extended_json"] = json.dumps(ext, ensure_ascii=False)  # 写回扩展维度
    sets = ", ".join(f"{k}=:{k}" for k in columns)  # 构造 SET 子句
    db.execute(text(f"UPDATE doctrine_statement SET {sets} WHERE id=:id"),  # 执行更新
               {**columns, "id": statement_id})  # 绑定参数
    audit_service.record(db, user_id, user_name, "doctrine_statement_update",  # 审计动作
                         "doctrine_statement", resource_id=str(statement_id),  # 对象
                         before={"status": row["status"]}, after=columns,  # 变更前后
                         clearance=5)  # 密级
    db.commit()  # 提交事务
    return get(db, statement_id)  # 返回最新条目


def stats(db: Session) -> dict:  # 全局条目统计
    """返回真实条令知识条目的规模与覆盖统计。"""
    g = db.execute(text(  # 分级统计
        "SELECT grade, COUNT(*) FROM doctrine_statement WHERE deleted_at IS NULL GROUP BY grade")
    ).all()  # 取得结果
    docs = db.execute(text(  # 覆盖文档数
        "SELECT COUNT(DISTINCT document_id) FROM doctrine_statement WHERE deleted_at IS NULL")
    ).scalar_one()  # 标量结果
    slots = db.execute(text(  # 槽位覆盖统计
        "SELECT SUM(CASE WHEN subject IS NOT NULL THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN task IS NOT NULL THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN rule IS NOT NULL THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN condition IS NOT NULL THEN 1 ELSE 0 END),"
        "SUM(CASE WHEN effect IS NOT NULL THEN 1 ELSE 0 END) "
        "FROM doctrine_statement WHERE deleted_at IS NULL")).one()  # 取得槽位计数
    aligned = db.execute(text(  # 已挂接实例的条目数
        "SELECT COUNT(*) FROM doctrine_statement WHERE deleted_at IS NULL AND instance_ids_json!='[]'")
    ).scalar_one()  # 标量结果
    # 扩展维度覆盖统计（逐列真实非空计数）
    ext_expr = ", ".join(f"SUM(CASE WHEN {k} IS NOT NULL THEN 1 ELSE 0 END)" for k in EXTENDED_LABELS)
    ext_row = db.execute(text(  # 查询扩展维度覆盖
        f"SELECT {ext_expr} FROM doctrine_statement WHERE deleted_at IS NULL"
    )).one()  # 取得计数
    strength = db.execute(text(  # 规范强度分布
        "SELECT COALESCE(normative_strength,'unspecified'), COUNT(*) FROM doctrine_statement "
        "WHERE deleted_at IS NULL GROUP BY 1"
    )).all()  # 取得分布
    rel = db.execute(text(  # 条目间语义关系统计
        "SELECT relation_code, COUNT(*) FROM statement_relation GROUP BY 1"
    )).all()  # 取得分布
    return {"total": sum(int(v) for _, v in g), "documents": int(docs),  # 总数与文档数
            "grades": {k: int(v) for k, v in g},  # 分级
            "slots": dict(zip(("subject", "task", "rule", "condition", "effect"),
                              [int(x or 0) for x in slots])),  # 五核心槽覆盖
            "extended": {k: int(v or 0) for k, v in zip(EXTENDED_LABELS, ext_row)},  # 扩展维度覆盖
            "normativeStrength": {str(k): int(v) for k, v in strength},  # 规范强度分布
            "statementRelations": {str(k): int(v) for k, v in rel},  # 条目间关系分布
            "instanceAligned": int(aligned)}  # 实例挂接数

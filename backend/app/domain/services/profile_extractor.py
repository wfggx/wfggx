"""上传即抽画像：从条令原文自动填充管理属性与画像字段（段1.5）。

业务契约：
- 只从标题、文件名与正文首页（前 3 页）抽取，避免把正文术语误当身份元数据。
- 每个命中字段同时产出证据锚点（来源位置 + 原文片段 + 置信度），写入 profile.meta_json，
  支撑九维来源契约中的「证据锚点 / 抽取通道 / 置信度」三维。
- 密级不自动推断：始终沿用上传者显式选择的密级，防止自动升级造成越权。
- 命中文号或发布机构且置信度达标时给出 ready_to_confirm 建议，
  由导入策略决定自动确认还是等待人工复核；自动确认同样写审计。
"""
from __future__ import annotations  # 引入延迟注解，降低类型标注的运行时开销

import re  # 正则匹配条令编号、日期与出版机构
from pathlib import Path  # 从原始文件名提取候选文号
from typing import Any  # 证据映射与画像结果的字典类型标注

# 美军及联盟条令编号前缀，覆盖陆军/海军陆战队/海军/空军/联合/北约体系
_DOC_PREFIX = (
    r"ADRP|ATP|FM|AR|DA\s*Pam|JP|MCRP|MCM|NTTP|AFTTP|AFDD|AFH|"
    r"NDP|NTRP|MCWP|DODI|DoDD|STANAG|APP|FMFM|MCWP"
)
# 文号主体：数字段可含小数点与字母后缀；斜杠后的联合编号由下一次匹配独立捕获
_DOC_BODY = r"\d+[A-Za-z]?(?:[-.]\d+[A-Za-z]?)*"
# 使用字母环视而非 \b：中文标题紧邻文号时（如「ATP 3-21.21斯特赖克」）\b 会误截断末段
_DOC_RE = re.compile(rf"(?<![A-Za-z])({_DOC_PREFIX})\s*[- ]?\s*({_DOC_BODY})(?![0-9A-Za-z])", re.IGNORECASE)
# PDF 抽取常把编号连字符两侧拆出空格（如「FM 4- 02.7」），需先粘合
_SPLIT_NUM_RE = re.compile(r"(\d)\s+[-]\s+(\d)")
_PAGE_RE = re.compile(r"=====\s*PAGE\s+\d+\s*=====", re.IGNORECASE)  # 规范化文本的页标记
_DATE_RE = re.compile(  # 英文月份日期与 ISO 日期，覆盖首页出版日期常见写法
    r"\b(?:(?P<day>\d{1,2})\s+)?"
    r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December|"
    r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?"
    r"(?:,)?\s+(?P<year>(?:19|20)\d{2})\b"
    r"|(?P<iso>(?:19|20)\d{2}-\d{2}(?:-\d{2})?)",
    re.IGNORECASE,
)
_MONTHS = {  # 英文月份名到两位月份数字的映射
    "january": "01", "jan": "01", "february": "02", "feb": "02",  # 一月与二月
    "march": "03", "mar": "03", "april": "04", "apr": "04",  # 三月与四月
    "may": "05", "june": "06", "jun": "06", "july": "07", "jul": "07",  # 五月至七月
    "august": "08", "aug": "08", "september": "09", "sep": "09", "sept": "09",  # 八月与九月
    "october": "10", "oct": "10", "november": "11", "nov": "11",  # 十月与十一月
    "december": "12", "dec": "12",  # 十二月
}
_REVISION_RE = re.compile(  # 修订号/版次标识，仅采信显式声明
    r"\b(?:Change|Revision|Version|Edition|Supersession)\s*#?\s*(\d+(?:\.\d+)?)\b",
    re.IGNORECASE,
)
# 出版机构词典：规范机构名 -> 原文匹配模式；按长度倒序优先匹配更完整表述
_ORG_RULES: list[tuple[str, re.Pattern[str]]] = [  # 机构规则表按 specificity 排列
    ("Headquarters, Department of the Army", re.compile(r"Headquarters,?\s+Department\s+of\s+the\s+Army", re.I)),  # 陆军总部
    ("US Army", re.compile(r"\b(?:Department\s+of\s+the\s+Army|U\.?S\.?\s+Army|United\s+States\s+Army)\b", re.I)),  # 陆军
    ("US Marine Corps", re.compile(r"\b(?:Headquarters,?\s+U\.?S\.?\s+Marine\s+Corps|Department\s+of\s+the\s+Navy|U\.?S\.?\s+Marine\s+Corps|Marine\s+Corps)\b", re.I)),  # 海军陆战队
    ("US Navy", re.compile(r"\b(?:Department\s+of\s+the\s+Navy|U\.?S\.?\s+Navy|Naval\s+Warfare\s+Development\s+Command)\b", re.I)),  # 海军
    ("US Air Force", re.compile(r"\b(?:Department\s+of\s+the\s+Air\s+Force|U\.?S\.?\s+Air\s+Force|Air\s+Force)\b", re.I)),  # 空军
    ("Joint Chiefs of Staff", re.compile(r"\bJoint\s+Chiefs\s+of\s+Staff\b", re.I)),  # 参联会
    ("NATO", re.compile(r"\b(?:NATO|North\s+Atlantic\s+Treaty\s+Organization)\b", re.I)),  # 北约
]
# 领域标签词典：条令主题关键词 -> 归属领域标签，与 ADRP 1-03 既有标签体系保持一致
_DOMAIN_RULES: dict[str, tuple[str, ...]] = {  # 领域标签映射，按出现顺序取前若干项
    "movement and maneuver": ("movement and maneuver", "maneuver", "mobilization", "deployment", "tactical movement"),  # 机动与机动战
    "warfighting function": ("warfighting function", "combined arms", "close combat", "lethality"),  # 作战职能
    "fire support": ("fire support", "artillery", "field artillery", "targeting", "fires"),  # 火力支援
    "intelligence": ("intelligence", "reconnaissance", "collection", "analysis and control"),  # 情报
    "logistics": ("logistics", "sustainment", "supply", "transportation", "maintenance"),  # 后勤
    "health service support": ("health service support", "medical", "casualty", "hospital"),  # 卫勤保障
    "cbrn": ("chemical, biological, radiological", "cbrn", "nuclear", "biological", "radiological"),  # 化生放核
    "command and control": ("command and control", "c2", "mission command", "command post"),  # 指挥控制
    "force protection": ("force protection", "air defense", "security operations"),  # 部队防护
    "engineer": ("engineer", "mobility", "countermobility", "survivability"),  # 工程兵
    "aviation": ("aviation", "air assault", "airborne", "air support"),  # 航空兵
    "cyber": ("cyber", "cyberspace", "information operations"),  # 网络空间
    "joint operations": ("joint", "multiservice", "multi-service", "interagency"),  # 联合作战
    "tactics": ("tactics", "infantry", "platoon", "battalion", "brigade", "company"),  # 战术
}
# 业务类型映射：出版类型关键词 -> 业务类型标签
_BUSINESS_RULES: list[tuple[str, str]] = [  # 出版类型到业务类型的映射
    ("army techniques publication", "techniques"),  # 技术出版物
    ("army doctrine publication", "doctrine"),  # 条令出版物
    ("field manual", "doctrine"),  # 野战手册
    ("marine corps reference publication", "doctrine"),  # 陆战队参考出版物
    ("naval tactics, techniques, and procedures", "tactics, techniques, and procedures"),  # 海军战术技术程序
    ("air force tactics, techniques, and procedures", "tactics, techniques, and procedures"),  # 空军战术技术程序
    ("multi-service", "multi-service"),  # 多军种联合
    ("joint publication", "joint"),  # 联合出版物
]
# 层级标签映射：出版类型到作战/知识层级
_LEVEL_RULES: list[tuple[str, str]] = [  # 层级标签判定规则
    ("army doctrine publication", "doctrine"),  # 条令层
    ("army techniques publication", "techniques"),  # 技术层
    ("field manual", "doctrine"),  # 野战手册归条令层
    ("joint publication", "strategic"),  # 联合出版物归战略层
    ("multi-service", "tactical"),  # 多军种战术程序归战术层
    ("tactics, techniques, and procedures", "tactical"),  # 战术技术程序归战术层
]
# 文号前缀到默认层级标签的映射（作为出版类型未显式出现时的兜底）
_PREFIX_LEVEL = {  # 前缀兜底层级
    "ADRP": "doctrine", "FM": "doctrine", "JP": "strategic",  # 条令/野战手册/联合出版物
    "ATP": "techniques", "MCRP": "doctrine", "NTTP": "tactical", "AFTTP": "tactical",  # 技术/战术出版物
}
# 文号前缀到默认领域标签的映射
_PREFIX_DOMAIN = {  # 前缀兜底领域
    "ADRP": "warfighting function", "ATP": "tactics", "JP": "joint operations",  # 通用条令/技术/联合
    "MCRP": "tactics", "NTTP": "tactics", "AFTTP": "tactics",  # 军种战术程序
}


def _head_text(text: str, max_pages: int = 3, max_chars: int = 9000) -> str:  # 截取正文首页候选区
    """剥离页标记后截取前 3 页，避免正文术语污染身份元数据。"""
    body = _PAGE_RE.sub(" ", text or "")  # 移除页标记，保留段落分隔
    return body[:max_chars]  # 截断到首页窗口，控制正则开销


def _evidence(field: str, value: Any, source: str, snippet: str, channel: str, confidence: float) -> dict:  # 组装字段级证据
    """构造单字段证据锚点，供管理属性面板展示与来源追溯。"""
    return {  # 返回证据结构，字段与九维来源契约对齐
        "field": field, "value": value, "source": source,  # 字段名、抽取值、来源位置
        "snippet": (snippet or "").strip()[:180],  # 原文片段截断，避免过长污染界面
        "channel": channel, "confidence": round(confidence, 2),  # 抽取通道与置信度
    }


def _normalize_doc_no(prefix: str, body: str) -> str:  # 规范化文号写法
    """统一前缀大小写与空格：如 `*ATP 3-20.15` -> `ATP 3-20.15`。"""
    pre = re.sub(r"\s+", " ", prefix.strip()).upper()  # 前缀统一大写并折叠空格
    return f"{pre} {body.strip()}"  # 前缀与编号之间保留一个空格


def _valid_doc_body(body: str) -> bool:  # 过滤编号碎片
    """拒绝 PDF 断词产生的「FM 4」类碎片，只保留完整编号段。"""
    return ("-" in body or "." in body) and len(re.sub(r"[^0-9]", "", body)) >= 3  # 至少含分隔符且数字足够长


def _extract_doc_nos(texts: list[tuple[str, str]]) -> tuple[str | None, list[str], dict | None]:  # 抽取主文号与联合别名
    """按来源优先级抽取文号；多军种联合出版保留全部别名，排除 supersedes 旧版句。"""
    ordered: list[str] = []  # 按出现顺序收集去重后的文号
    evidence: dict | None = None  # 首个命中的证据锚点
    for source, content in texts:  # 按文件名、标题、正文首页的顺序扫描
        body = _SPLIT_NUM_RE.sub(r"\1-\2", content or "")  # 粘合 PDF 拆开的连字符编号
        # 旧版被替代说明中的编号不是本文档身份，切除该子句
        if source == "page1":  # 仅正文首页需要排除 supersedes 句
            body = "\n".join(re.split(r"supersedes|superseded\s+by", ln, flags=re.I)[0] for ln in body.splitlines())
        for m in _DOC_RE.finditer(body):  # 逐条匹配条令编号
            if not _valid_doc_body(m.group(2)):  # 跳过断词碎片
                continue  # 不收录无效编号
            no = _normalize_doc_no(m.group(1), m.group(2))  # 规范化命中文本
            if no in ordered:  # 去重，避免同一编号重复记录
                continue  # 跳过已收录编号
            ordered.append(no)  # 记录新编号
            if evidence is None:  # 首个命中即作为主文号证据
                evidence = _evidence("docNo", no, source, m.group(0), "profile_rule",  # 构造文号证据
                                     0.98 if source in ("filename", "title") else 0.9)
    if not ordered:  # 未命中任何文号
        return None, [], None  # 返回空结果
    return ordered[0], ordered[1:], evidence  # 首个为主文号，其余为联合出版别名


def _extract_org(texts: list[tuple[str, str]]) -> tuple[str | None, dict | None]:  # 抽取发布机构
    """按机构 specificity 顺序匹配，优先采信更完整的总部表述。"""
    for source, content in texts:  # 逐来源扫描
        for org, pattern in _ORG_RULES:  # 按完整度顺序尝试机构规则
            m = pattern.search(content or "")  # 在当前来源中查找机构
            if m:  # 命中机构
                return org, _evidence("issuingOrg", org, source, m.group(0),  # 构造机构证据
                                      "profile_rule", 0.95 if source in ("filename", "title") else 0.88)
    return None, None  # 未命中则返回空


def _extract_date(head: str) -> tuple[str | None, dict | None]:  # 抽取生效/出版日期
    """从首页取出版日期，显式排除 supersedes 旧版参考日期。"""
    lines = [ln.strip() for ln in head.splitlines() if ln.strip()]  # 按行切分首页文本
    # 首页往往把多行合并为单行，因此先按 supersedes 切掉旧版说明句
    for ln in lines:  # 逐行扫描
        clause = re.split(r"supersedes|superseded\s+by|dated\s+\d", ln, flags=re.I)[0]  # 排除旧版日期句
        for m in _DATE_RE.finditer(clause):  # 匹配日期
            if m.group("iso"):  # ISO 格式日期
                val = m.group("iso")  # 直接使用标准化日期
            else:  # 英文月份日期
                mon = _MONTHS.get(m.group("month").lower())  # 查月份数字
                if not mon:  # 月份未识别
                    continue  # 跳过该候选
                year = m.group("year")  # 取年份
                day = m.group("day")  # 取日（可能为空）
                val = f"{year}-{mon}-{int(day):02d}" if day else f"{year}-{mon}"  # 组装 ISO 日期或年月
            return val, _evidence("effectiveFrom", val, "page1", ln, "profile_rule", 0.86)  # 返回首个有效日期
    return None, None  # 首页无可用日期


def _extract_revision(head: str) -> tuple[str | None, dict | None]:  # 抽取修订号/版次
    """仅采信 Change / Revision / Version / Edition 显式声明。"""
    m = _REVISION_RE.search(head or "")  # 匹配修订标识
    if not m:  # 未命中
        return None, None  # 返回空，不臆造修订号
    val = f"Change {m.group(1)}" if m.group(0).lower().startswith("change") else m.group(1)  # 统一修订表述
    return val, _evidence("revisionNo", val, "page1", m.group(0), "profile_rule", 0.85)  # 返回修订证据


def _detect_language(text: str) -> str:  # 检测正文语言
    """按中英文字符占比判定语言，供后续翻译链路使用。"""
    sample = (text or "")[:4000]  # 取前 4000 字符作为样本
    letters = sum(1 for c in sample if c.isascii() and c.isalpha())  # 统计英文字母
    han = sum(1 for c in sample if "\u4e00" <= c <= "\u9fff")  # 统计汉字
    if han > 20 and han >= letters * 0.15:  # 中文占比达标
        return "zh"  # 判定中文
    if letters > 30:  # 英文字符充分（短封面同样可判定）
        return "en"  # 判定英文
    return "auto"  # 证据不足时保持自动


def _extract_tags(head: str, title: str, doc_no: str | None) -> tuple[dict[str, list[str]], dict[str, Any]]:  # 抽取三维标签
    """基于标题与首页主题词映射领域/业务/层级标签，并记录命中词证据。"""
    corpus = f"{title or ''}\n{head[:3000]}".lower()  # 仅用标题与首页前 3000 字做标签判定
    domain: list[str] = []  # 领域标签集合
    domain_hits: list[str] = []  # 命中词，供证据展示
    for tag, keywords in _DOMAIN_RULES.items():  # 遍历领域词表
        if any(kw in corpus for kw in keywords):  # 任一关键词命中
            domain.append(tag)  # 加入领域标签
            domain_hits.extend(k for k in keywords if k in corpus)  # 收集命中词
    prefix = (doc_no or "").split(" ")[0].upper()  # 取文号前缀作为兜底依据
    if not domain and prefix in _PREFIX_DOMAIN:  # 无主题命中时用前缀兜底
        domain.append(_PREFIX_DOMAIN[prefix])  # 补充默认领域标签
        domain_hits.append(prefix)  # 记录兜底依据
    business: list[str] = []  # 业务类型标签
    level: list[str] = []  # 层级标签
    for kw, tag in _BUSINESS_RULES:  # 遍历出版类型业务规则
        if kw in corpus and tag not in business:  # 命中且未重复
            business.append(tag)  # 加入业务类型
    for kw, tag in _LEVEL_RULES:  # 遍历层级规则
        if kw in corpus and tag not in level:  # 命中且未重复
            level.append(tag)  # 加入层级标签
    if not level and prefix in _PREFIX_LEVEL:  # 出版类型未命中时用前缀兜底
        level.append(_PREFIX_LEVEL[prefix])  # 补充默认层级
    tags = {"domainTags": domain[:4], "businessTypes": business[:3], "levelTags": level[:3]}  # 组装标签结果
    ev = _evidence("tags", tags, "page1+title", ", ".join(domain_hits[:8]), "profile_rule",  # 构造标签证据
                   0.82 if domain_hits else 0.5)
    return tags, ev  # 返回标签与证据


def extract_profile(*, text: str, filename: str, title: str | None, classification: int) -> dict[str, Any]:  # 画像自动抽取主入口
    """从导入文本抽取画像候选；不直接改库，由调用方落库并写审计。"""
    head = _head_text(text)  # 取正文首页候选区
    stem = Path(filename or "").stem  # 取原始文件名（不含扩展名）
    display_title = title or stem  # 展示标题优先于文件名
    sources = [(s, c) for s, c in (("filename", stem), ("title", title or ""), ("page1", head)) if c]  # 组装来源优先级

    doc_no, aliases, doc_ev = _extract_doc_nos(sources)  # 抽取主文号与联合别名
    issuing_org, org_ev = _extract_org(sources)  # 抽取发布机构
    effective_from, date_ev = _extract_date(head)  # 抽取生效/出版日期
    revision_no, rev_ev = _extract_revision(head)  # 抽取修订号
    tags, tag_ev = _extract_tags(head, display_title, doc_no)  # 抽取三维标签
    language = _detect_language(text or head or display_title)  # 检测语言

    evidence: dict[str, Any] = {}  # 汇总字段级证据
    for ev in (doc_ev, org_ev, date_ev, rev_ev, tag_ev):  # 逐项收录非空证据
        if ev:  # 仅收录命中证据
            evidence[ev["field"]] = ev  # 以字段名为键
    confidence = 0.0  # 综合置信度从 0 起算
    confidence += 0.45 if doc_no else 0.0  # 文号是最强身份信号
    confidence += 0.20 if issuing_org else 0.0  # 发布机构次之
    confidence += 0.15 if effective_from else 0.0  # 生效日期加分
    confidence += 0.10 if tags["domainTags"] else 0.0  # 领域标签加分
    confidence += 0.10 if display_title else 0.0  # 标题加分

    warnings: list[str] = []  # 收集影响自动确认的提示
    if not doc_no:  # 未命中文号
        warnings.append("未能从标题/文件名/首页识别条令编号，请人工核对文号")  # 提示人工补录
    if not issuing_org:  # 未命中机构
        warnings.append("未能识别发布机构，请人工核对")  # 提示人工补录
    if not effective_from:  # 未命中日期
        warnings.append("未能识别生效/出版日期，请人工核对")  # 提示人工补录
    ready = bool(doc_no or issuing_org) and confidence >= 0.45  # 达到自动确认建议阈值

    result: dict[str, Any] = {  # 画像候选字段，与 ProfileUpsert 契约对齐
        "doc_no": doc_no,  # 主文号
        "revision_no": revision_no,  # 修订号
        "issuing_org": issuing_org,  # 发布机构
        "effective_from": effective_from,  # 生效/出版日期
        "effective_to": None,  # 失效日期通常不在首页声明，保持空
        "domain_tags": tags["domainTags"],  # 领域标签
        "business_types": tags["businessTypes"],  # 业务类型标签
        "level_tags": tags["levelTags"],  # 层级标签
        "language": language,  # 语言判定
        "classification": classification,  # 沿用上传者显式密级，不自动推断
        "confidence": round(confidence, 2),  # 综合置信度
        "ready_to_confirm": ready,  # 是否满足自动确认建议条件
        "alias_doc_nos": aliases,  # 联合出版编号别名
        "evidence": evidence,  # 字段级证据锚点
        "warnings": warnings,  # 人工核对提示
    }
    return result  # 返回画像候选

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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
from functools import lru_cache  # 引入 functools：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from app.domain.services.term_match import build_pattern  # 引入 app.domain.services.term_match：提供本模块所需的基础能力

# 七要素触发词 → semantic_role（中文 + 英文，英文用于真实外军条令如 ADRP 1-03）
_TRIGGERS: list[tuple[str, str]] = [
    (r"职责|负责|遂行|承担|任务|\b(?:tasks?|perform(?:s|ed|ance)?|execut(?:e|es|ed|ion)|conduct(?:s|ed)?|mission|responsib(?:le|ility)|dut(?:y|ies))\b", "SR-02"), # 调用 dut：执行对应业务步骤
    (r"应当|必须|禁止|不得|规则|原则|\b(?:shall|must|principles?|prohibit(?:ed|s|ion)?|will\s+not|rules?\s+of\s+engagement)\b", "SR-03"), # 调用 prohibit：执行对应业务步骤
    (r"条件|环境|态势|地域|空域|\b(?:conditions?|environment(?:al)?|terrain|weather|situations?|locations?)\b", "SR-04"), # 调用 environment：执行对应业务步骤
    (r"目标|目的|旨在|\b(?:objectives?|purposes?|aim|goals?|end\s+state)\b", "SR-05"), # 调用 b：执行对应业务步骤
    (r"效果|效能|结果|达成|\b(?:effects?|effectiveness|results?|achiev(?:e|es|ed)|outcomes?)\b", "SR-06"), # 调用 achiev：执行对应业务步骤
    (r"协调|协同|配合|支援|隶属|指挥|\b(?:coordinat(?:e|es|ed|ion)|synchroniz(?:e|es|ed|ation)|support(?:s|ed|ive)?|command(?:s|ed)?|control(?:s|ed)?|integrat(?:e|es|ed|ion)|collaborat(?:e|es|ed|ion))\b", "SR-07"), # 调用 collaborat：执行对应业务步骤
]
_REL_RE = re.compile( # 定义模块级常量 _REL_RE，约束处理边界
    r"([\u4e00-\u9fffA-Za-z]{2,12})\s*(协调|协同|支援|配合|指挥|隶属|控制|保障)\s*([\u4e00-\u9fffA-Za-z]{2,12})" # 按业务契约完成当前步骤处理
)
_REL_EN_RE = re.compile( # 定义模块级常量 _REL_EN_RE，约束处理边界
    r"\b([A-Za-z][A-Za-z\-]{2,20}(?:\s+[A-Za-z][A-Za-z\-]{2,20}){0,2})\s+" # 调用 b：执行对应业务步骤
    r"(coordinat(?:e|es|ed|ion)|synchroniz(?:e|es|ed|ation)|support(?:s|ed|ive)?|" # 调用 support：执行对应业务步骤
    r"command(?:s|ed)?|control(?:s|ed)?|direct(?:s|ed)?|integrat(?:e|es|ed|ion)|" # 调用 integrat：执行对应业务步骤
    r"collaborat(?:e|es|ed|ion))\s+" # 调用 collaborat：执行对应业务步骤
    r"([A-Za-z][A-Za-z\-]{2,20}(?:\s+[A-Za-z][A-Za-z\-]{2,20}){0,2})\b" # 按业务契约完成当前步骤处理
)
_ENT_RE = re.compile(r"[\u4e00-\u9fff]{2,10}(?:部队|机构|中心|指挥官|区域|系统|力量)") # 定义模块级常量 _ENT_RE，约束处理边界
_ENT_ART_RE = re.compile(r"\bART\s+\d+(?:\.\d+){1,4}\s+[A-Z][A-Z0-9 ,\-']{2,90}") # 定义模块级常量 _ENT_ART_RE，约束处理边界
_MAX_ITEMS = 40 # 定义模块级常量 _MAX_ITEMS，约束处理边界

# 通用关系词 → DM2 关系契约码（避免裸动词被 C3 判为未声明关系类型）
_GENERIC_REL_CODE = {
    "协调": "R25", "协同": "R25", "配合": "R25", "隶属": "R10", # 映射 协调 → R25", "协同": "R25", "配合": "R25", "隶属": "R10，用于筛选与中文展示
    "指挥": "R24", "控制": "R24", "支援": "R08", "保障": "R08", # 映射 指挥 → R24", "控制": "R24", "支援": "R08", "保障": "R08，用于筛选与中文展示
    "coordinat": "R25", "synchroniz": "R25", "integrat": "R25", # 映射 coordinat → R25", "synchroniz": "R25", "integrat": "R25，用于筛选与中文展示
    "collaborat": "R25", "support": "R08", "command": "R24", # 映射 collaborat → R25", "support": "R08", "command": "R24，用于筛选与中文展示
    "control": "R24", "direct": "R24", # 映射 control → R24", "direct": "R24，用于筛选与中文展示
}


def _rel_code(verb: str) -> str: # 调用 _rel_code：执行对应业务步骤
    v = (verb or "").strip().lower() # 调用 lower：执行对应业务步骤
    if v in _GENERIC_REL_CODE:  # 条件判定：v in _GENERIC_REL_CODE:，命中后进入对应处理分支
        return _GENERIC_REL_CODE[v] # 返回当前计算或渲染结果
    for prefix, code in _GENERIC_REL_CODE.items():  # 遍历处理：数据条目、编码，逐项执行下方逻辑
        if len(prefix) >= 4 and v.startswith(prefix):  # 条件判定：len(prefix) >= 4 and v.startswith(prefix):，命中后进入对应处理分支
            return code  # 返回编码，作为本步骤输出
    return "R29"  # hasAspect：保守兜底，仍属于 DM2 契约声明的关系


@lru_cache(maxsize=4096)  # 声明装饰器 @lru_cache：附加路由、校验或缓存等横切能力
def _pattern_for(surface: str): # 调用 _pattern_for：执行对应业务步骤
    return build_pattern(surface) # 调用 build_pattern：执行对应业务步骤


# 词典索引常驻缓存：由 extraction_service 在任务启动时注入，避免每段重复序列化 1 万+ 词条
_INDEX_CACHE: dict = {"surfaces": [], "relations": {}, "key": None}
_SURFACE_BUCKET: dict = {"key": None, "byToken": {}, "byChar": {}} # 接口入参 _SURFACE_BUCKET，由调用方按契约传入


def configure(index: dict) -> None: # 调用 configure：执行对应业务步骤
    """注入标准术语抽取索引（与领域本体同源）。"""
    _INDEX_CACHE["surfaces"] = [ # 传入或设定 对应字段：按业务契约赋值
        {k: v for k, v in s.items() if k != "pattern"}  # 设定 数据条目：数据条目
        for s in (index.get("surfaces") or [])  # 遍历处理：s in (index.get("surfaces") or [])，逐项执行下方逻辑
    ]
    _INDEX_CACHE["relations"] = index.get("relations") or {} # 调用 get：按键读取字段值
    _INDEX_CACHE["key"] = id(_INDEX_CACHE["surfaces"]) # 调用 id：执行对应业务步骤
    _SURFACE_BUCKET["key"] = None # 传入或设定 对应字段：按业务契约赋值


def _candidate_surfaces(text: str, surfaces: list[dict]) -> list[dict]: # 调用 _candidate_surfaces：执行对应业务步骤
    """按首词/首字倒排预筛，避免上万条正则逐段全量扫描。"""
    key = id(surfaces) # 调用 id：执行对应业务步骤
    if _SURFACE_BUCKET["key"] != key:  # 条件判定：_SURFACE_BUCKET["key"] != key:，命中后进入对应处理分支
        by_token: dict[str, list[dict]] = {} # 接口入参 by_token，由调用方按契约传入
        by_char: dict[str, list[dict]] = {} # 接口入参 by_char，由调用方按契约传入
        for td in surfaces:  # 遍历处理：td in surfaces:，逐项执行下方逻辑
            s = (td.get("surface") or "").strip() # 调用 strip：执行对应业务步骤
            if not s:  # 条件判定：not s:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            if re.match(r"[A-Za-z0-9]", s):  # 条件判定：re.match(r"[A-Za-z0-9]", s):，命中后进入对应处理分支
                tok = re.split(r"[\s\-/]+", s.lower())[0] # 调用 lower：执行对应业务步骤
                by_token.setdefault(tok, []).append(td) # 调用 append：追加条目到集合
            else:  # 兜底分支：上述条件均未命中时执行
                by_char.setdefault(s[0], []).append(td) # 调用 append：追加条目到集合
        _SURFACE_BUCKET.update(key=key, byToken=by_token, byChar=by_char) # 调用 update：更新已有记录
    text_low = text.lower() # 调用 lower：执行对应业务步骤
    tokens = set(re.findall(r"[a-z0-9]+", text_low)) # 调用 findall：执行对应业务步骤
    out: list[dict] = [] # 接口入参 out，由调用方按契约传入
    seen_ids: set[int] = set() # 接口入参 seen_ids，由调用方按契约传入
    for tok in tokens:  # 遍历处理：tok in tokens:，逐项执行下方逻辑
        for td in _SURFACE_BUCKET["byToken"].get(tok, []):  # 遍历处理：td in _SURFACE_BUCKET["byToken"].get(tok, []，逐项执行下方逻辑
            if id(td) not in seen_ids:  # 条件判定：id(td) not in seen_ids:，命中后进入对应处理分支
                seen_ids.add(id(td)) # 调用 id：执行对应业务步骤
                out.append(td) # 调用 append：追加条目到集合
    chars = set(re.findall(r"[\u4e00-\u9fff]", text)) # 调用 findall：执行对应业务步骤
    for ch in chars:  # 遍历处理：ch in chars:，逐项执行下方逻辑
        for td in _SURFACE_BUCKET["byChar"].get(ch, []):  # 遍历处理：td in _SURFACE_BUCKET["byChar"].get(ch, []):，逐项执行下方逻辑
            if id(td) not in seen_ids:  # 条件判定：id(td) not in seen_ids:，命中后进入对应处理分支
                seen_ids.add(id(td)) # 调用 id：执行对应业务步骤
                out.append(td) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def _role_for(text: str) -> list[str]: # 调用 _role_for：执行对应业务步骤
    roles = {"SR-01"} # 设定 roles：保存当前步骤处理结果
    for pattern, role in _TRIGGERS:  # 遍历处理：角色，逐项执行下方逻辑
        if re.search(pattern, text):  # 条件判定：re.search(pattern, text):，命中后进入对应处理分支
            roles.add(role)  # 执行调用：角色
    return sorted(roles) # 调用 sorted：执行对应业务步骤


def _label_pair(value: str) -> tuple[str, str | None]: # 调用 _label_pair：执行对应业务步骤
    """统一中文主名称：英文原文只作为 labelEn 详情。"""
    from app.domain.services import label_service  # 引入 app.domain.services：提供本模块所需的基础能力

    value = (value or "").strip() # 调用 strip：执行对应业务步骤
    zh = label_service.zh_label(value) # 调用 zh_label：执行对应业务步骤
    en = value if not label_service.has_zh(value) else None # 调用 has_zh：执行对应业务步骤
    return zh, en # 返回当前计算或渲染结果


def _evidence(text: str, para_id: int, page_no: int, quote: str, start: int, end: int) -> dict | None: # 调用 _evidence：执行对应业务步骤
    """校验引文与原文 char 区间逐字一致，否则不产出（C8 硬门禁）。"""
    if start < 0 or end > len(text) or text[start:end] != quote or not quote.strip():  # 条件判定：start < 0 or end > len(text) or text[start:en，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    return {"para_id": para_id, "page_no": page_no, "quote": quote, # 返回当前计算或渲染结果
            "char_start": start, "char_end": end}  # 处理字符起始偏移、字符结束偏移


def _extract_context(messages: list[dict]) -> dict: # 调用 _extract_context：执行对应业务步骤
    """从 user message 的 JSON 载荷取上下文（由 extraction_service 注入）。"""
    for m in reversed(messages):  # 遍历处理：m in reversed(messages):，逐项执行下方逻辑
        content = m.get("content", "") # 调用 get：按键读取字段值
        if isinstance(content, str):  # 条件判定：isinstance(content, str):，命中后进入对应处理分支
            marker = "__KG_CONTEXT__" # 设定 marker：保存当前步骤处理结果
            if marker in content:  # 条件判定：marker in content:，命中后进入对应处理分支
                payload = content.split(marker, 1)[1].strip()  # 设定 结构化载荷：结构化载荷
                try:  # 进入异常保护块，捕获下游依赖或数据异常
                    return json.loads(payload)  # 返回结构化载荷，作为本步骤输出
                except json.JSONDecodeError:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                    return {} # 返回当前计算或渲染结果
    return {} # 返回当前计算或渲染结果


def _standard_hits(text: str, surfaces: list[dict]) -> list[dict]: # 调用 _standard_hits：执行对应业务步骤
    """标准术语词典扫描：倒排预筛 + 长词优先 + 区间去重。"""
    spans: list[dict] = [] # 接口入参 spans，由调用方按契约传入
    for td in _candidate_surfaces(text, surfaces):  # 遍历处理：td in _candidate_surfaces(text, surfaces):，逐项执行下方逻辑
        pat = _pattern_for(td["surface"]) # 调用 _pattern_for：执行对应业务步骤
        if not pat:  # 条件判定：not pat:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        for m in pat.finditer(text):  # 遍历处理：m in pat.finditer(text):，逐项执行下方逻辑
            spans.append({ # 调用 append：追加条目到集合
                "start": m.start(), "end": m.end(), "quote": m.group(0), # 映射 start → m.start(), "end": m.end(), "quote": m.group(0)，用于筛选与中文展示
                "term": td,  # 处理运行术语库
            })
    # 长词优先；同长度按置信度降序
    spans.sort(key=lambda x: (-(x["end"] - x["start"]), -float(x["term"].get("confidence") or 0)))
    accepted: list[dict] = [] # 接口入参 accepted，由调用方按契约传入
    for hit in spans:  # 遍历处理：hit in spans:，逐项执行下方逻辑
        if any(not (hit["end"] <= a["start"] or hit["start"] >= a["end"]) for a in accepted):  # 条件判定：any(not (hit["end"] <= a["start"] or hit["sta，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        accepted.append(hit) # 调用 append：追加条目到集合
    return sorted(accepted, key=lambda x: x["start"]) # 调用 sorted：执行对应业务步骤


# DM2 域值与标准术语数据组的等价集合（Performer 可由组织或人员承载，资源可由能力/系统承载）
_GROUP_EQUIV: dict[str, set[str]] = {
    "Capability": {"Capability", "ResourceFlows"}, # 映射 Capability → {"Capability", "ResourceFlows"}，用于筛选与中文展示
    "ResourceFlows": {"Capability", "ResourceFlows"}, # 映射 ResourceFlows → {"Capability", "ResourceFlows"}，用于筛选与中文展示
    "Services": {"Services", "ResourceFlows"}, # 映射 Services → {"Services", "ResourceFlows"}，用于筛选与中文展示
    "InformationAndData": {"InformationAndData", "Goals"}, # 映射 InformationAndData → {"InformationAndData", "Goals"}，用于筛选与中文展示
}


def _group_ok(actual: str | None, expected: set[str]) -> bool: # 调用 _group_ok：执行对应业务步骤
    if not actual:  # 条件判定：not actual:，命中后进入对应处理分支
        return False # 返回当前计算或渲染结果
    if actual in expected:  # 条件判定：actual in expected:，命中后进入对应处理分支
        return True # 返回当前计算或渲染结果
    for key, equiv in _GROUP_EQUIV.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        if key in expected and actual in equiv:  # 条件判定：key in expected and actual in equiv:，命中后进入对应处理分支
            return True # 返回当前计算或渲染结果
    return False # 返回当前计算或渲染结果


def _dm2_relations(text: str, hits: list[dict], para_id: int, # 调用 _dm2_relations：执行对应业务步骤
                   page_no: int, relations: dict) -> list[dict]: # 字段 page_no，定义数据结构契约
    """依托 DM2 域值契约抽取关系候选。"""
    anchors = [h for h in hits if h["term"].get("elementType") != "relation"  # 设定 anchors：本体要素类型、关系、运行术语库
               and h["term"].get("dm2Group")]  # 处理运行术语库
    rel_hits = [h for h in hits if h["term"].get("elementType") == "relation"  # 设定 rel_hits：本体要素类型、关系、运行术语库
                and h["term"].get("dm2RelationCode")]  # 处理运行术语库
    out: list[dict] = [] # 接口入参 out，由调用方按契约传入
    seen: set[tuple[str, int, int]] = set() # 接口入参 seen，由调用方按契约传入
    for rh in rel_hits:  # 遍历处理：rh in rel_hits:，逐项执行下方逻辑
        code = rh["term"]["dm2RelationCode"]  # 设定 编码：运行术语库
        spec = relations.get(code) or {}  # 设定 spec：编码
        doms, ranges = set(spec.get("domainGroups") or []), set(spec.get("rangeGroups") or []) # 调用 get：按键读取字段值
        if not doms or not ranges:  # 条件判定：not doms or not ranges:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        before = [h for h in anchors if h["end"] <= rh["start"] and rh["start"] - h["end"] <= 140 # 设定 before：保存当前步骤处理结果
                  and _group_ok(h["term"].get("dm2Group"), doms)]  # 处理运行术语库
        after = [h for h in anchors if h["start"] >= rh["end"] and h["start"] - rh["end"] <= 140 # 设定 after：保存当前步骤处理结果
                 and _group_ok(h["term"].get("dm2Group"), ranges)]  # 处理运行术语库
        if not before or not after:  # 条件判定：not before or not after:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        src, dst = before[-1], after[0] # 传入 src, dst 参数
        s_node, t_node = src["term"].get("nodeId"), dst["term"].get("nodeId")  # 设定 s_node, t_node：运行术语库
        if not s_node or not t_node or str(s_node) == str(t_node):  # 条件判定：not s_node or not t_node or str(s_node) == st，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        start, end = min(src["start"], dst["end"]), max(src["start"], dst["end"]) # 调用 max：执行对应业务步骤
        quote = text[start:end] # 设定 quote：保存当前步骤处理结果
        ev = _evidence(text, para_id, page_no, quote, start, end) # 调用 _evidence：执行对应业务步骤
        key = (code, start, end)  # 设定 key：编码
        if not ev or key in seen:  # 条件判定：not ev or key in seen:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen.add(key) # 调用 add：执行对应业务步骤
        out.append({ # 调用 append：追加条目到集合
            "layer": "relation",  # 处理关系、本体层级
            "label": f"{src['term']['canonical']} {rh['term']['canonical']} {dst['term']['canonical']}",  # 处理中文字段标签映射、运行术语库
            "labelEn": f"{src['term']['labelEn']} {spec.get('name', '')} {dst['term']['labelEn']}",  # 处理英文标签、运行术语库、名称
            "semantic_roles": ["SR-07"], "source_channel": "llm",  # 处理抽取通道、大模型通道
            "elementType": "relation", "dm2RelationCode": code,  # 处理本体要素类型、关系、编码
            "standardTermCode": rh["term"].get("termCode"),  # 处理运行术语库
            "relation": {"type": code, "domain_node_id": str(s_node),  # 处理关系、编码
                         "range_node_id": str(t_node)}, # 映射 range_node_id → str(t_node)}，用于筛选与中文展示
            "confidence": 0.72, "needs_review": True, "evidence": ev,  # 处理置信度、证据锚点
        })
    return out # 返回当前计算或渲染结果


def extract(messages: list[dict], json_schema: dict) -> dict: # 调用 extract：执行对应业务步骤
    """规则通道 complete 实现，返回 {items:[...]}。"""
    ctx = _extract_context(messages) # 调用 _extract_context：执行对应业务步骤
    text = ctx.get("text", "") # 调用 get：按键读取字段值
    para_id = int(ctx.get("para_id", 0)) # 调用 get：按键读取字段值
    page_no = int(ctx.get("page_no", 1)) # 调用 get：按键读取字段值
    node_codes = set(ctx.get("node_codes", [])) # 调用 get：按键读取字段值
    task_nodes = {t.get("task_code"): t for t in ctx.get("task_nodes", []) if isinstance(t, dict)}  # 设定 task_nodes：ART 任务码
    surfaces = ctx.get("standardSurfaces") or _INDEX_CACHE["surfaces"]  # 设定 surfaces：标准术语词典锚点集
    relations = ctx.get("dm2Relations") or _INDEX_CACHE["relations"]  # 设定 relations：DM2 R01~R37 关系契约
    scope = ctx.get("ontologyScope") or {}  # 设定 scope：领域本体抽取范围
    # 严格领域本体模式：仅保留绑定 L1 本体锚点的标准术语与 DM2 域值关系候选，
    # 关闭无本体锚点的通用正则兜底，确保抽取结果 100% 来自所选领域本体。
    strict_scope = bool(scope)
    allow_art = (not strict_scope # 设定 allow_art：保存当前步骤处理结果
                 or (not scope.get("elementTypes") or "task" in scope["elementTypes"]))  # 执行调用：本体要素类型集合、任务要素
    if strict_scope and scope.get("domains") and "art_task" not in scope["domains"]:  # 条件判定：领域来源集合，命中后进入对应处理分支
        allow_art = False # 设定 allow_art：保存当前步骤处理结果
    items: list[dict[str, Any]] = []  # 设定 数据条目：数据条目

    # 1) 标准术语集锚定抽取（六类要素）
    hits = _standard_hits(text, surfaces)
    for hit in hits:  # 遍历处理：hit in hits:，逐项执行下方逻辑
        td = hit["term"]  # 设定 td：运行术语库
        quote, start, end = hit["quote"], hit["start"], hit["end"] # 传入或设定 对应字段：按业务契约赋值
        ev = _evidence(text, para_id, page_no, quote, start, end) # 调用 _evidence：执行对应业务步骤
        if not ev:  # 条件判定：not ev:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        etype = td.get("elementType") or "entity"  # 设定 etype：本体要素类型、实体要素
        # 关系类词条不单独产出悬空关系候选，仅由 _dm2_relations 按域值契约产出
        if etype == "relation":
            continue # 按业务契约完成当前步骤处理
        conf = float(td.get("confidence") or 0.8)  # 设定 conf：置信度
        # 过短通用词需人工复核，避免噪声直接入库
        generic = len(quote.strip()) <= 6 and " " not in quote.strip()
        if generic:  # 条件判定：generic:，命中后进入对应处理分支
            conf = round(conf * 0.72, 3) # 调用 round：执行对应业务步骤
        roles = [td.get("semanticRole") or "SR-01"] # 调用 get：按键读取字段值
        if etype in ("action", "rule", "axiom", "function"):  # 条件判定：函数要素、动作要素、公理要素、规则通道，命中后进入对应处理分支
            for r in _role_for(text):  # 遍历处理：r in _role_for(text):，逐项执行下方逻辑
                if r not in roles and len(roles) < 2:  # 条件判定：r not in roles and len(roles) < 2:，命中后进入对应处理分支
                    roles.append(r) # 调用 append：追加条目到集合
        label_zh = td["canonical"]  # 设定 中文标签：中文标签
        item: dict[str, Any] = { # 接口入参 item，由调用方按契约传入
            "layer": "relation" if etype == "relation" else "entity",  # 设定 关系、本体层级：关系、实体要素
            "label": label_zh, "labelEn": td.get("labelEn"),  # 处理中文标签、英文标签、中文字段标签映射
            "term": quote, "termCode": td.get("termCode"),  # 处理运行术语库
            "standardTermCode": td.get("termCode"), # 映射 standardTermCode → td.get("termCode")，用于筛选与中文展示
            "elementType": etype, "dm2Group": td.get("dm2Group"),  # 处理本体要素类型
            "dm2RelationCode": td.get("dm2RelationCode"), # 映射 dm2RelationCode → td.get("dm2RelationCode")，用于筛选与中文展示
            "semantic_roles": roles, "source_channel": "llm",  # 处理抽取通道、大模型通道
            "confidence": round(conf, 3), "needs_review": conf < 0.8,  # 处理置信度
            "evidence": ev,  # 处理证据锚点
        }
        nid = td.get("nodeId") # 调用 get：按键读取字段值
        if nid and str(nid) in node_codes:  # 条件判定：nid and str(nid) in node_codes:，命中后进入对应处理分支
            item["ontology_node_id"] = str(nid)  # 设定 本体节点锚点：本体节点锚点
        items.append(item)  # 执行调用：数据条目

    # 2) DM2 关系骨架抽取
    items.extend(_dm2_relations(text, hits, para_id, page_no, relations))

    # 3) 通用正则兜底（标准术语未覆盖的中文关系/实体与 ART 任务标题）
    seen_quotes = {it["evidence"]["quote"] for it in items}
    for m in (_REL_RE.finditer(text) if not strict_scope else []):  # 遍历处理：m in (_REL_RE.finditer(text) if not strict_s，逐项执行下方逻辑
        quote = m.group(0) # 调用 group：执行对应业务步骤
        if quote in seen_quotes:  # 条件判定：quote in seen_quotes:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end()) # 调用 end：执行对应业务步骤
        if not ev:  # 条件判定：not ev:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen_quotes.add(quote) # 调用 add：执行对应业务步骤
        items.append({  # 处理数据条目
            "layer": "relation", "label": f"{m.group(1)} {m.group(2)} {m.group(3)}",  # 处理关系、本体层级、中文字段标签映射
            "semantic_roles": ["SR-07"], "source_channel": "llm",  # 处理抽取通道、大模型通道
            "confidence": 0.55, "needs_review": True,  # 处理置信度
            "relation": {"type": _rel_code(m.group(2)), "domain_node_id": None, "range_node_id": None},  # 处理关系
            "dm2RelationCode": _rel_code(m.group(2)), # 映射 dm2RelationCode → _rel_code(m.group(2))，用于筛选与中文展示
            "evidence": ev,  # 处理证据锚点
        })
    for m in (_REL_EN_RE.finditer(text) if not strict_scope else []):  # 遍历处理：m in (_REL_EN_RE.finditer(text) if not stric，逐项执行下方逻辑
        quote = m.group(0) # 调用 group：执行对应业务步骤
        if quote in seen_quotes:  # 条件判定：quote in seen_quotes:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end()) # 调用 end：执行对应业务步骤
        if not ev:  # 条件判定：not ev:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen_quotes.add(quote) # 调用 add：执行对应业务步骤
        label_zh, label_en = _label_pair(quote)  # 设定 中文标签、英文标签：中文标签、英文标签
        items.append({  # 处理数据条目
            "layer": "relation", "label": label_zh, "labelEn": label_en,  # 处理中文标签、英文标签、关系、本体层级、中文字段标签映射
            "semantic_roles": ["SR-07"], "source_channel": "llm",  # 处理抽取通道、大模型通道
            "confidence": 0.55, "needs_review": True,  # 处理置信度
            "relation": {"type": _rel_code(m.group(2)), "domain_node_id": None, "range_node_id": None},  # 处理关系
            "dm2RelationCode": _rel_code(m.group(2)), # 映射 dm2RelationCode → _rel_code(m.group(2))，用于筛选与中文展示
            "evidence": ev,  # 处理证据锚点
        })
    for m in (_ENT_RE.finditer(text) if not strict_scope else []):  # 遍历处理：m in (_ENT_RE.finditer(text) if not strict_s，逐项执行下方逻辑
        quote = m.group(0) # 调用 group：执行对应业务步骤
        if quote in seen_quotes:  # 条件判定：quote in seen_quotes:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end()) # 调用 end：执行对应业务步骤
        if not ev:  # 条件判定：not ev:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen_quotes.add(quote) # 调用 add：执行对应业务步骤
        matched = next((c for c in node_codes if c.lower() in quote.lower()), None) # 调用 lower：执行对应业务步骤
        label_zh, label_en = _label_pair(quote)  # 设定 中文标签、英文标签：中文标签、英文标签
        items.append({  # 处理数据条目
            "layer": "entity", "label": label_zh, "labelEn": label_en,  # 处理中文标签、英文标签、实体要素、本体层级、中文字段标签映射
            "semantic_roles": _role_for(text), "source_channel": "llm",  # 处理抽取通道、大模型通道
            "ontology_node_id": matched,  # 处理本体节点锚点
            "confidence": 0.62 if matched else 0.5,  # 处理置信度
            "needs_review": True, "evidence": ev,  # 处理证据锚点
        })
    for m in (_ENT_ART_RE.finditer(text) if allow_art else []):  # 遍历处理：m in (_ENT_ART_RE.finditer(text) if allow_ar，逐项执行下方逻辑
        quote = m.group(0).strip() # 调用 strip：执行对应业务步骤
        ev = _evidence(text, para_id, page_no, quote, m.start(), m.end()) # 调用 end：执行对应业务步骤
        if not ev or quote in seen_quotes:  # 条件判定：not ev or quote in seen_quotes:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        seen_quotes.add(quote) # 调用 add：执行对应业务步骤
        code_match = re.search(r"\bART\s+(\d+(?:\.\d+)*)\b", quote) # 调用 search：执行对应业务步骤
        task_code = code_match.group(1) if code_match else None  # 设定 ART 任务码：ART 任务码
        task = task_nodes.get(task_code) if task_code else None  # 设定 任务要素：ART 任务码
        matched = (f"ART-{task_code}" if task_code and f"ART-{task_code}" in node_codes else None) \
            or (task_code if task_code in node_codes else None) \
            or next((c for c in node_codes if c.startswith("L0-000")), None) \
            or next((c for c in node_codes if c.startswith("L0-001")), None) # 调用 startswith：执行对应业务步骤
        roles = (task.get("semanticRoles") if task else None) or ["SR-01", "SR-02"]  # 设定 roles：任务要素
        label_zh, label_en = _label_pair(quote)  # 设定 中文标签、英文标签：中文标签、英文标签
        items.append({  # 处理数据条目
            "layer": "entity", "label": label_zh, "labelEn": label_en,  # 处理中文标签、英文标签、实体要素、本体层级、中文字段标签映射
            "semantic_roles": roles, "source_channel": "llm",  # 处理抽取通道、大模型通道
            "ontology_node_id": matched, "taskCode": task_code,  # 处理本体节点锚点、ART 任务码
            "confidence": 0.82 if task else (0.68 if matched else 0.55),  # 处理置信度、任务要素
            "needs_review": not bool(task), "evidence": ev,  # 处理证据锚点、任务要素
        })

    # 优先保留标准术语与 DM2 关系候选，其次兜底候选
    items.sort(key=lambda x: -float(x.get("confidence") or 0))
    return {"items": items[:_MAX_ITEMS]}  # 返回数据条目，作为本步骤输出

"""术语对齐领域服务（灌数段4）。

五分类判定（继承 S6）：existing / synonym_acronym / new / conflict / domain_extension。
规则通道实现：以术语词典扫描段落，按命中来源与上下文信号分类；
无匹配但符合领域构词模式→new；同一 surface 命中多术语→conflict；
命中且上下文含扩展信号（如"扩展/延伸至/包括"）→domain_extension。
低置信(<阈值)强制 needs_review，绝不静默套用最近术语。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
from collections import defaultdict  # 引入 collections：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.errors import BadRequestError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service, reading_text_service  # 引入 app.domain.services：审计服务、阅读文本服务
from app.domain.services.term_match import (  # 引入 app.domain.services.term_match：提供本模块所需的基础能力
    build_pattern, is_stopword_surface, normalize_key, # 按业务契约完成当前步骤处理
)
from app.infrastructure.repositories import alignment_repo, document_repo  # 引入 app.infrastructure.repositories：文档仓储

_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）

# 领域构词模式：中文"XX作战/火力/指挥/控制/规则/目标/部队/职能"等、英文多词大写短语
_DOMAIN_CN = re.compile(r"[\u4e00-\u9fff]{2,8}(?:作战|火力|指挥|控制|规则|目标|部队|职能|行动|力量|区域|效果)")
_DOMAIN_EN = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b") # 定义模块级常量 _DOMAIN_EN，约束处理边界
_EXTEND_SIGNAL = re.compile(r"扩展|延伸|拓展|包括|涵盖|适用于|extends?|includes?|expands?", re.IGNORECASE) # 定义模块级常量 _EXTEND_SIGNAL，约束处理边界


def _classify_surface(surface: str, para_text: str, canonical_map: dict[str, int], # 调用 _classify_surface：执行对应业务步骤
                      alias_map: dict[str, list[dict]], # 字段 alias_map，定义数据结构契约
                      hit_key: str | None = None) -> tuple[str, int | None, float]: # 接口入参 hit_key，由调用方按契约传入
    """返回 (match_type, target_term_id, confidence)。

    hit_key 为提取阶段记录的归一化命中 key；有则直接复用，避免从 surface
    原文反推导致词形不一致（如复数/连字符原文无法命中词典）。
    """
    key = hit_key or normalize_key(surface) # 调用 normalize_key：执行对应业务步骤
    hits: dict[int, dict] = {} # 接口入参 hits，由调用方按契约传入
    # canonical 完全一致（existing，含 label_en 英文别名）
    if key in canonical_map:
        hits[canonical_map[key]] = {"kind": "existing"} # 传入或设定 对应字段：按业务契约赋值
    # 别名/缩写命中（synonym_acronym）
    for a in alias_map.get(key, []):
        hits[a["term_id"]] = {"kind": "synonym_acronym", "label_type": a["label_type"]} # 传入或设定 对应字段：按业务契约赋值

    if len(hits) > 1:  # 条件判定：len(hits) > 1:，命中后进入对应处理分支
        # 同一 surface 指向多个术语 → conflict（互斥定义待人工裁决）
        return "conflict", None, 0.55
    if len(hits) == 1:  # 条件判定：len(hits) == 1:，命中后进入对应处理分支
        tid, info = next(iter(hits.items()))  # 设定 tid, info：数据条目
        if _EXTEND_SIGNAL.search(para_text):  # 条件判定：_EXTEND_SIGNAL.search(para_text):，命中后进入对应处理分支
            # 命中但有语义扩展信号 → domain_extension
            return "domain_extension", tid, 0.6
        if info["kind"] == "existing":  # 条件判定：info["kind"] == "existing":，命中后进入对应处理分支
            return "existing", tid, 0.92 # 返回当前计算或渲染结果
        conf = 0.85 if info.get("label_type") == "abbr" else 0.78 # 调用 get：按键读取字段值
        return "synonym_acronym", tid, conf # 返回当前计算或渲染结果
    # 无匹配 → new（低置信，强制复核）
    return "new", None, 0.5


_KEY_BUCKET: dict = {"key": None, "byToken": {}, "byChar": {}} # 接口入参 _KEY_BUCKET，由调用方按契约传入


def _candidate_keys(text: str, keys: set[str]) -> list[str]: # 调用 _candidate_keys：执行对应业务步骤
    """首词/首字倒排预筛：避免每段对完整词典全量跑正则。"""
    sig = (id(keys), len(keys)) # 调用 len：获取集合长度
    if _KEY_BUCKET["key"] != sig:  # 条件判定：_KEY_BUCKET["key"] != sig:，命中后进入对应处理分支
        by_token: dict[str, list[str]] = {} # 接口入参 by_token，由调用方按契约传入
        by_char: dict[str, list[str]] = {} # 接口入参 by_char，由调用方按契约传入
        for key in keys:  # 遍历处理：key in keys:，逐项执行下方逻辑
            if not key or len(key) < 2:  # 条件判定：not key or len(key) < 2:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            if re.match(r"[A-Za-z0-9]", key):  # 条件判定：re.match(r"[A-Za-z0-9]", key):，命中后进入对应处理分支
                tok = re.split(r"[\s\-/]+", key.lower())[0] # 调用 lower：执行对应业务步骤
                by_token.setdefault(tok, []).append(key) # 调用 append：追加条目到集合
            else:  # 兜底分支：上述条件均未命中时执行
                by_char.setdefault(key[0], []).append(key) # 调用 append：追加条目到集合
        _KEY_BUCKET.update(key=sig, byToken=by_token, byChar=by_char) # 调用 update：更新已有记录
    out: list[str] = [] # 接口入参 out，由调用方按契约传入
    seen: set[str] = set() # 接口入参 seen，由调用方按契约传入
    for tok in set(re.findall(r"[a-z0-9]+", text.lower())):  # 遍历处理：tok in set(re.findall(r"[a-z0-9]+", text.low，逐项执行下方逻辑
        for key in _KEY_BUCKET["byToken"].get(tok, []):  # 遍历处理：key in _KEY_BUCKET["byToken"].get(tok, []):，逐项执行下方逻辑
            if key not in seen:  # 条件判定：key not in seen:，命中后进入对应处理分支
                seen.add(key) # 调用 add：执行对应业务步骤
                out.append(key) # 调用 append：追加条目到集合
    for ch in set(re.findall(r"[\u4e00-\u9fff]", text)):  # 遍历处理：ch in set(re.findall(r"[\u4e00-\u9fff]", tex，逐项执行下方逻辑
        for key in _KEY_BUCKET["byChar"].get(ch, []):  # 遍历处理：key in _KEY_BUCKET["byChar"].get(ch, []):，逐项执行下方逻辑
            if key not in seen:  # 条件判定：key not in seen:，命中后进入对应处理分支
                seen.add(key) # 调用 add：执行对应业务步骤
                out.append(key) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def _extract_surfaces(text: str, canonical_map: dict[str, int], # 调用 _extract_surfaces：执行对应业务步骤
                      alias_map: dict[str, list[dict]]) -> dict[str, str]: # 字段 alias_map，定义数据结构契约
    """扫描段落，返回 {surface原文: 归一化命中key}。

    词典命中走词形归一匹配（单复数/连字符/大小写），并把命中 key 一并返回，
    供 _classify_surface 直接复用——这是修复"对齐错配"的关键。
    """
    found: dict[str, str] = {} # 接口入参 found，由调用方按契约传入
    sig = (len(canonical_map), len(alias_map)) # 调用 len：获取集合长度
    if _KEY_BUCKET.get("dictSig") != sig:  # 条件判定：_KEY_BUCKET.get("dictSig") != sig:，命中后进入对应处理分支
        _KEY_BUCKET["dictSig"] = sig # 传入或设定 对应字段：按业务契约赋值
        _KEY_BUCKET["allKeys"] = set(canonical_map) | set(alias_map) # 调用 set：设定字段值
    # 词典命中（倒排预筛后逐词形归一匹配）
    for key in _candidate_keys(text, _KEY_BUCKET["allKeys"]):
        pat = build_pattern(key) # 调用 build_pattern：执行对应业务步骤
        if not pat:  # 条件判定：not pat:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        for m in pat.finditer(text):  # 遍历处理：m in pat.finditer(text):，逐项执行下方逻辑
            surface = text[m.start():m.end()] # 调用 end：执行对应业务步骤
            # 词典命中优先：不被后续构词模式覆盖
            found[surface] = key
    # 领域构词模式（补充 new 候选）——过滤停用词/散文片段误报
    for rx in (_DOMAIN_CN, _DOMAIN_EN):
        for m in rx.finditer(text):  # 遍历处理：m in rx.finditer(text):，逐项执行下方逻辑
            surface = m.group(0).strip() # 调用 strip：执行对应业务步骤
            if len(surface) < 2 or is_stopword_surface(surface):  # 条件判定：len(surface) < 2 or is_stopword_surface(surfa，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            found.setdefault(surface, normalize_key(surface)) # 调用 normalize_key：执行对应业务步骤
    return found # 返回当前计算或渲染结果


def analyze(db: Session, *, document_id: int, idempotency_key: str | None,  # 定义 analyze：幂等键、文档归属
            user_id: int, user_name: str, prefer_zh: bool = False) -> dict:  # 处理操作人名称、操作人标识、译文先行
    """段4：生成术语对齐候选（幂等）。前置：画像 confirmed。"""
    ver = alignment_repo.get_latest_confirmed_version(db, document_id)  # 设定 ver：文档归属
    if not ver:  # 条件判定：not ver:，命中后进入对应处理分支
        raise BadRequestError("文档无已确认画像，禁止术语对齐")  # 抛出异常：BadRequestError("文档无已确认画像，禁止术语对齐")，中止当前流程并向上层传播

    if idempotency_key:  # 条件判定：幂等键，命中后进入对应处理分支
        cached = document_repo.get_idempotency(db, idempotency_key)  # 设定 cached：幂等键、文档仓储
        if cached:  # 条件判定：cached:，命中后进入对应处理分支
            result = json.loads(cached["result_json"])  # 设定 结果：结果
            result["idempotent"] = True  # 设定 结果：结果
            return result  # 返回结果，作为本步骤输出

    doc = db.execute(text("SELECT * FROM document WHERE id=:id"), {"id": document_id}).mappings().first()  # 设定 doc：文档归属、浏览器文档对象
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播

    paragraphs = reading_text_service.effective_paragraphs(db, ver["id"], prefer_zh=prefer_zh)  # 按译文先行策略取语义扫描段落
    terms, alias_map, canonical_map = alignment_repo.load_term_dict(db, _settings.max_clearance_level) # 调用 load_term_dict：执行对应业务步骤

    candidates: list[dict] = [] # 接口入参 candidates，由调用方按契约传入
    by_surface: dict[str, list[str]] = defaultdict(list) # 接口入参 by_surface，由调用方按契约传入
    for p in paragraphs:  # 遍历处理：p in paragraphs:，逐项执行下方逻辑
        para_text = p["text"] # 设定 para_text：保存当前步骤处理结果
        for surface, key in _extract_surfaces(para_text, canonical_map, alias_map).items():  # 遍历处理：数据条目，逐项执行下方逻辑
            match_type, tid, conf = _classify_surface(surface, para_text, canonical_map, alias_map, hit_key=key) # 调用 _classify_surface：执行对应业务步骤
            needs_review = conf < _settings.confidence_threshold # 设定 needs_review：保存当前步骤处理结果
            candidates.append({ # 调用 append：追加条目到集合
                "para_id": p["id"], "surface": surface, "match_type": match_type, # 映射 para_id → p["id"], "surface": surface, "match_type": match_type，用于筛选与中文展示
                "target_term_id": tid, # 映射 target_term_id → tid，用于筛选与中文展示
                "confidence": round(conf, 3), "needs_review": needs_review,  # 处理置信度
            })
            by_surface[surface].append(match_type) # 调用 append：追加条目到集合

    inserted = alignment_repo.insert_candidates(db, ver["id"], candidates) # 调用 insert_candidates：执行对应业务步骤
    distribution: dict[str, int] = defaultdict(int) # 接口入参 distribution，由调用方按契约传入
    for c in candidates:  # 遍历处理：c in candidates:，逐项执行下方逻辑
        distribution[c["match_type"]] += 1 # 传入或设定 对应字段：按业务契约赋值

    result = {  # 设定 结果：结果
        "document_id": document_id, "version_id": ver["id"],  # 处理文档归属、版本归属
        "total": len(candidates), "inserted": inserted,  # 处理总条数
        "distribution": dict(distribution), # 映射 distribution → dict(distribution)，用于筛选与中文展示
        "term_dict_size": len(terms), "idempotent": False, "preferZh": prefer_zh, # 映射 term_dict_size → len(terms), "idempotent": False，用于筛选与中文展示
    }
    if idempotency_key:  # 条件判定：幂等键，命中后进入对应处理分支
        document_repo.save_idempotency(db, idempotency_key, result)  # 执行调用：幂等键、文档仓储、结果
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "alignment_analyze", "document",  # 处理操作人名称、浏览器文档对象、操作人标识
        resource_id=str(document_id), after=result, clearance=doc["classification"],  # 设定 resource_id：密级、文档归属、密级权限
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出


def decide(db: Session, *, candidate_id: int, decision: str, note: str | None, # 调用 decide：执行对应业务步骤
           user_id: int, user_name: str) -> dict:  # 处理操作人名称、操作人标识
    """裁决对齐候选（approved/rejected），写审计。"""
    if decision not in ("approved", "rejected"):  # 条件判定：decision not in ("approved", "rejected"):，命中后进入对应处理分支
        raise BadRequestError("decision 只能是 approved/rejected")  # 抛出异常：BadRequestError("decision 只能是 approved/rejected")，中止当前流程并向上层传播
    c = alignment_repo.get_candidate(db, candidate_id) # 调用 get_candidate：执行对应业务步骤
    if not c:  # 条件判定：not c:，命中后进入对应处理分支
        raise NotFoundError("候选不存在")  # 抛出异常：NotFoundError("候选不存在")，中止当前流程并向上层传播
    before = {"decision": c["decision"]} # 设定 before：保存当前步骤处理结果
    updated = alignment_repo.decide_candidate(db, candidate_id, decision, user_id)  # 设定 updated：操作人标识
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "alignment_decision", "term_alignment_candidate",  # 处理操作人名称、操作人标识
        resource_id=str(candidate_id), before=before, after={"decision": decision, "note": note}, # 调用 str：转换为字符串
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return updated  # type: ignore[return-value]

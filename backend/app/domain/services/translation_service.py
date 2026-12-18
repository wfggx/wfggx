"""文本翻译领域服务：中英互译（AI 三级降级 cloud→ollama→rule + 术语库约束）。

- 证据锚点保持到段落（para_id），翻译不改写原文，仅并存译文，可人工校对/批准。
- 主通道：LLM 三级降级链（DegradedProvider.complete_text），提示词注入术语库保证术语一致。
- 兜底通道：军事词典 + 术语库规则替换（离线常驻、可审计）。
- method='rule' 可强制走离线规则；否则走配置的降级链（由 LLM_MODE 决定起点）。
"""
from __future__ import annotations

import json
import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.domain.services import audit_service
from app.infrastructure.ai.provider import DegradedProvider
from app.infrastructure.repositories import capabilities_repo as repo
from app.infrastructure.repositories import document_repo

# 军事条令英→中基础词典（规则兜底通道；可查全术语库补充）
_EN_ZH = {
    "army": "陆军", "task": "任务", "mission": "使命", "operation": "作战行动",
    "operations": "作战行动", "objective": "目标", "capability": "能力",
    "command": "指挥", "control": "控制", "support": "支援", "sustainment": "保障",
    "intelligence": "情报", "surveillance": "监视", "reconnaissance": "侦察",
    "fire": "火力", "movement": "机动", "maneuver": "机动", "defense": "防御",
    "offense": "进攻", "tactical": "战术的", "operational": "战役的", "strategic": "战略的",
    "unit": "部队", "force": "部队", "soldier": "士兵", "leader": "指挥员",
    "platoon": "排", "company": "连", "battalion": "营", "brigade": "旅",
    "division": "师", "corps": "军", "team": "分队", "squad": "班",
    "doctrine": "条令", "doctrinal": "条令的", "principle": "原则", "principles": "原则",
    "procedure": "程序", "procedures": "程序", "doctrine publication": "条令出版物",
    "fundamental": "基本原则", "guide": "指南", "guidance": "指导",
    "theater": "战区", "area": "区域", "zone": "区域", "position": "阵地",
    "enemy": "敌方", "friendly": "友方", "threat": "威胁", "risk": "风险",
    "decision": "决策", "plan": "计划", "planning": "计划制定", "execution": "执行",
    "effect": "效果", "effects": "效果", "outcome": "结果", "goal": "目的",
    "information": "信息", "knowledge": "知识", "communication": "通信",
    "system": "系统", "network": "网络", "logistics": "后勤", "supply": "补给",
    "maintenance": "维护", "transportation": "运输", "engineering": "工程",
    "protection": "防护", "survivability": "生存力", "lethality": "杀伤力",
    "coordination": "协同", "cooperation": "合作", "integration": "一体化",
    "synchronization": "同步", "flexibility": "灵活性", "initiative": "主动权",
    "mass": "集中", "economy": "节约", "security": "安全", "surprise": "突然性",
    "simplicity": "简明", "credibility": "可信性", "deterrence": "威慑",
    "training": "训练", "readiness": "战备", "deployment": "部署", "employment": "运用",
    "phase": "阶段", "step": "步骤", "process": "过程", "method": "方法",
    "responsibility": "职责", "authority": "权限", "accountability": "责任",
    "relationship": "关系", "environment": "环境", "condition": "条件",
    "characteristic": "特性", "attribute": "属性", "requirement": "需求",
    "capabilities": "能力", "tasks": "任务", "levels": "层级", "warfare": "战争",
    "land": "陆上", "air": "空中", "ground": "地面", "joint": "联合",
    "combined": "合成", "expeditionary": "远征", "campaign": "战役",
    "battle": "战斗", "engagement": "交战", "attack": "攻击", "delay": "迟滞",
    "withdraw": "撤退", "relief": "解围", "occupy": "占领", "secure": "确保",
    "destroy": "摧毁", "neutralize": "压制", "suppress": "压制", "fix": "牵制",
}
_ZH_EN = {v.strip(): k for k, v in _EN_ZH.items() if v.strip() and v.strip() != k}

# 模块级降级链单例（复用熔断器/信号量；rule_text_fn 从 messages 解析上下文）
_provider: DegradedProvider | None = None


def _get_provider() -> DegradedProvider:
    global _provider
    if _provider is None:
        _provider = DegradedProvider(rule_text_fn=_rule_text_from_messages)
    return _provider


def _rule_text_from_messages(messages: list[dict]) -> tuple[str, float]:
    """规则兜底：从 system 消息解析 target_lang 与术语表，翻译 user 末条原文。"""
    system = ""
    source = ""
    for m in messages:
        if m.get("role") == "system":
            system = m.get("content", "")
        elif m.get("role") == "user":
            source = m.get("content", "")
    match = re.search(r"TARGET_LANG=(\w+)", system)
    target = match.group(1) if match else "zh"
    term_map: dict[str, str] = {}
    for line in system.splitlines():
        if " => " in line:
            en, zh = line.split(" => ", 1)
            term_map[en.strip().lower()] = zh.strip()
    return translate_text(source, target, term_map)


def _load_term_dict(db: Session) -> dict[str, str]:
    """从术语库加载 en→zh canonical 映射（definition 含中文时取中文名）。"""
    mapping: dict[str, str] = {}
    for r in db.execute(text("SELECT canonical, language, definition FROM term WHERE deleted_at IS NULL")):
        en, lang, definition = r[0], r[1], r[2]
        if lang == "en" and definition and any("\u4e00" <= c <= "\u9fff" for c in definition):
            mapping[en.strip().lower()] = definition.strip()
    return mapping


def translate_text(text: str, target_lang: str, term_map: dict[str, str] | None = None) -> tuple[str, float]:
    """规则翻译：术语/词典逐词替换 + 保持原句结构。返回 (译文, 置信度)。

    这是可审计的降级兜底通道；正式译文由人工在译文管理中校对批准。
    """
    term_map = term_map or {}
    result = text
    hits = 0
    total_tokens = 0
    if target_lang == "zh":
        phrases = sorted({**_EN_ZH, **term_map}.items(), key=lambda kv: -len(kv[0]))
        for en, zh in phrases:
            if not en or len(en) < 2:
                continue
            pattern = re.compile(r"\b" + re.escape(en) + r"\b", re.IGNORECASE)
            matches = list(pattern.finditer(result))
            if matches:
                hits += len(matches)
                result = pattern.sub(zh, result)
        result = re.sub(r"\s{2,}", " ", result).strip()
        total_tokens = max(1, len(re.findall(r"\b\w+\b", text)))
        confidence = round(min(0.85, 0.35 + hits / total_tokens), 3)
        return result + ("\n【规则译文·待人工校对】" if result != text else ""), confidence
    else:
        for zh, en in sorted(_ZH_EN.items(), key=lambda kv: -len(kv[0])):
            if zh in result:
                hits += result.count(zh)
                result = result.replace(zh, en)
        total_tokens = max(1, len(re.findall(r"[\u4e00-\u9fff]+", text)))
        confidence = round(min(0.85, 0.35 + hits / total_tokens), 3)
        return result + ("\n[rule translation - review required]" if result != text else ""), confidence


def _build_messages(source_text: str, src_lang: str, target_lang: str,
                    term_map: dict[str, str]) -> list[dict]:
    """构造翻译提示词：角色 + 术语表约束 + 目标语言标记（供规则通道解析）。"""
    lang_name = {"zh": "中文", "en": "英文"}.get(target_lang, target_lang)
    src_name = {"zh": "英文", "en": "中文"}.get(src_lang, src_lang)
    # 术语表：优先高置信术语，限制条数避免提示词过长
    term_lines = [f"{en} => {zh}" for en, zh in sorted(term_map.items(), key=lambda kv: -len(kv[0]))[:80]]
    glossary = "\n".join(term_lines) if term_lines else "（无术语表，按军事条令通用译法）"
    system = (
        "你是军事条令翻译专家。请将下列{src}文本翻译为{lang}。\n"
        "要求：\n"
        "1. 忠实原文、术语规范、语句通顺，不添加原文没有的内容。\n"
        "2. 严格使用下方术语对照表中的译法（左侧原文→右侧译文），保持术语一致。\n"
        "3. 仅输出译文正文，不要解释、不要标注、不要 markdown 围栏。\n"
        "4. 保留原文中的编号（如 ART 1.2.3）、缩写与标点结构。\n"
        "5. 必须使用简体中文汉字，禁止使用繁体字。\n\n"
        "术语对照表：\n{glossary}\n\n"
        "TARGET_LANG={target}"
    ).format(src=src_name, lang=lang_name, glossary=glossary, target=target_lang)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": source_text},
    ]


def generate(db: Session, *, document_id: int, version_id: int | None,
             target_lang: str, method: str, limit: int, user_id: int, user_name: str) -> dict:
    """批量生成段落译文（幂等 upsert by para+target_lang）。

    method='rule' 强制离线规则通道；否则走配置的三价降级链。
    """
    doc = db.execute(
        text("SELECT * FROM document WHERE id=:id AND deleted_at IS NULL"), {"id": document_id}
    ).mappings().first()
    if not doc:
        raise NotFoundError("文档不存在")
    if version_id is None:
        v = db.execute(
            text("SELECT id FROM document_version WHERE document_id=:d "
                 "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}
        ).first()
        if not v:
            raise BadRequestError("文档无版本，请先导入")
        version_id = int(v[0])
    paragraphs, _ = document_repo.list_paragraphs(db, version_id, None, limit, 0)
    if not paragraphs:
        raise BadRequestError("无段落可翻译，请先解析分段")

    term_map = _load_term_dict(db)
    src_lang = "zh" if doc.get("language") == "zh" else "en"
    if target_lang == src_lang:
        target_lang = "zh" if src_lang == "en" else "en"

    force_rule = str(method).lower() == "rule"
    provider = _get_provider()
    generated = 0
    conf_total = 0.0
    channels: dict[str, int] = {}
    degraded_samples: list[list[str]] = []
    model_used: str | None = None

    for p in paragraphs:
        if not p["text"].strip():
            continue
        if force_rule:
            translated, conf = translate_text(p["text"], target_lang, term_map)
            channel, degraded, model = "rule", [], "builtin-dict"
            method_val = "rule"
        else:
            messages = _build_messages(p["text"], src_lang, target_lang, term_map)
            env = provider.complete_text(messages)
            translated, conf = env.text, env.confidence
            channel = env.meta.get("channel_used", "rule")
            degraded = env.meta.get("degraded_from", [])
            model = env.meta.get("model")
            # LLM 通道补“待人工校对”提示（规则通道 translate_text 已自带）
            if channel != "rule":
                translated = translated.rstrip() + "\n【AI译文·待人工校对】"
            # DB 的 method 列只允许 rule/llm/manual 三类
            method_val = "rule" if channel == "rule" else "llm"
            if len(degraded_samples) < 3 and degraded:
                degraded_samples.append(list(degraded))
        repo.upsert_translation(
            db, document_id=document_id, version_id=version_id, para_id=p["id"],
            source_lang=src_lang, target_lang=target_lang, source_text=p["text"],
            translated_text=translated, method=method_val, confidence=conf, user_id=user_id,
            channel=channel, degraded_from=degraded, model=model,
        )
        generated += 1
        conf_total += conf
        channels[channel] = channels.get(channel, 0) + 1
        if model:
            model_used = model

    primary_channel = max(channels, key=channels.get) if channels else "rule"
    result = {
        "documentId": document_id, "versionId": version_id, "targetLang": target_lang,
        "generated": generated, "avgConfidence": round(conf_total / max(1, generated), 3),
        "method": "rule" if force_rule else "auto",
        "channel": primary_channel,
        "channelBreakdown": channels,
        "degradedFrom": degraded_samples,
        "model": model_used,
    }
    audit_service.record(
        db, user_id, user_name, "translation_generate", "document",
        resource_id=str(document_id),
        after={**result, "breakerStates": provider.breaker_states()},
        clearance=doc["classification"],
    )
    db.commit()
    return result

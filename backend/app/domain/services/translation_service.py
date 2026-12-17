"""文本翻译领域服务：中英互译（规则词典 + 术语库 + 可选 LLM 降级）。

证据锚点保持到段落（para_id），翻译不改写原文，仅并存译文，可人工校对/批准。
"""
from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequestError, NotFoundError
from app.domain.services import audit_service
from app.infrastructure.repositories import capabilities_repo as repo
from app.infrastructure.repositories import document_repo

_settings = get_settings()

# 军事条令英→中基础词典（规则通道；可查全术语库补充）
_EN_ZH = {
    "army": "陆军", "task": "任务", "mission": "使命", "operation": "作战行动",
    "operations": "作战行动", "objective": "目标", "capability": "能力",
    "command": "指挥", "control": "控制", "support": "支援", "sustainment": " sustainment保障",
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

    这是可审计的降级通道；正式译文由人工在译文管理中校对批准。
    """
    term_map = term_map or {}
    result = text
    hits = 0
    total_tokens = 0
    if target_lang == "zh":
        # 长短语优先（避免被短词先替换）
        phrases = sorted(
            {**_EN_ZH, **term_map}.items(), key=lambda kv: -len(kv[0])
        )
        for en, zh in phrases:
            if not en or len(en) < 2:
                continue
            pattern = re.compile(r"\b" + re.escape(en) + r"\b", re.IGNORECASE)
            matches = list(pattern.finditer(result))
            if matches:
                hits += len(matches)
                result = pattern.sub(zh, result)
        # 清理多余空格
        result = re.sub(r"\s{2,}", " ", result).strip()
        total_tokens = max(1, len(re.findall(r"\b\w+\b", text)))
        confidence = round(min(0.85, 0.35 + hits / total_tokens), 3)
        return result + ("\n【规则译文·待人工校对】" if result != text else ""), confidence
    else:
        # zh→en：短语替换
        for zh, en in sorted(_ZH_EN.items(), key=lambda kv: -len(kv[0])):
            if zh in result:
                hits += result.count(zh)
                result = result.replace(zh, en)
        total_tokens = max(1, len(re.findall(r"[\u4e00-\u9fff]+", text)))
        confidence = round(min(0.85, 0.35 + hits / total_tokens), 3)
        return result + ("\n[rule translation - review required]" if result != text else ""), confidence


def generate(db: Session, *, document_id: int, version_id: int | None,
             target_lang: str, method: str, limit: int, user_id: int, user_name: str) -> dict:
    """批量生成段落译文（幂等 upsert by para+target_lang）。"""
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
    generated, total_conf = 0, 0.0
    for p in paragraphs:
        if not p["text"].strip():
            continue
        translated, conf = translate_text(p["text"], target_lang, term_map)
        repo.upsert_translation(
            db, document_id=document_id, version_id=version_id, para_id=p["id"],
            source_lang=src_lang, target_lang=target_lang, source_text=p["text"],
            translated_text=translated, method="rule", confidence=conf, user_id=user_id,
        )
        generated += 1
        total_conf += conf
    result = {
        "documentId": document_id, "versionId": version_id, "targetLang": target_lang,
        "generated": generated, "avgConfidence": round(total_conf / max(1, generated), 3),
        "method": "rule",
    }
    audit_service.record(
        db, user_id, user_name, "translation_generate", "document",
        resource_id=str(document_id), after=result, clearance=doc["classification"],
    )
    db.commit()
    return result

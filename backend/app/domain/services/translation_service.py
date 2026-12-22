"""文本翻译领域服务：中英互译（AI 三级降级 cloud→ollama→rule + 术语库约束）。

- 证据锚点保持到段落（para_id），翻译不改写原文，仅并存译文，可人工校对/批准。
- 主通道：LLM 三级降级链（DegradedProvider.complete_text），提示词注入术语库保证术语一致。
- 兜底通道：军事词典 + 术语库规则替换（离线常驻、可审计）。
- method='rule' 可强制走离线规则；否则走配置的降级链（由 LLM_MODE 决定起点）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service  # 引入 app.domain.services：审计服务
from app.infrastructure.ai.provider import DegradedProvider  # 引入 app.infrastructure.ai.provider：提供本模块所需的基础能力
from app.infrastructure.repositories import capabilities_repo as repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.infrastructure.repositories import document_repo  # 引入 app.infrastructure.repositories：文档仓储

# 军事条令英→中基础词典（规则兜底通道；可查全术语库补充）
_EN_ZH = {
    "army": "陆军", "task": "任务", "mission": "使命", "operation": "作战行动",  # 处理任务要素
    "operations": "作战行动", "objective": "目标", "capability": "能力",  # 处理能力
    "command": "指挥", "control": "控制", "support": "支援", "sustainment": "保障", # 映射 command → 指挥", "control": "控制", "support": "支援", "sustainment": "保障，用于筛选与中文展示
    "intelligence": "情报", "surveillance": "监视", "reconnaissance": "侦察", # 映射 intelligence → 情报", "surveillance": "监视", "reconnaissance": "侦察，用于筛选与中文展示
    "fire": "火力", "movement": "机动", "maneuver": "机动", "defense": "防御", # 映射 fire → 火力", "movement": "机动", "maneuver": "机动", "defense": "防御，用于筛选与中文展示
    "offense": "进攻", "tactical": "战术的", "operational": "战役的", "strategic": "战略的", # 映射 offense → 进攻", "tactical": "战术的", "operational": "战役的", "strategic": "战略的，用于筛选与中文展示
    "unit": "部队", "force": "部队", "soldier": "士兵", "leader": "指挥员", # 映射 unit → 部队", "force": "部队", "soldier": "士兵", "leader": "指挥员，用于筛选与中文展示
    "platoon": "排", "company": "连", "battalion": "营", "brigade": "旅", # 映射 platoon → 排", "company": "连", "battalion": "营", "brigade": "旅，用于筛选与中文展示
    "division": "师", "corps": "军", "team": "分队", "squad": "班", # 映射 division → 师", "corps": "军", "team": "分队", "squad": "班，用于筛选与中文展示
    "doctrine": "条令", "doctrinal": "条令的", "principle": "原则", "principles": "原则", # 映射 doctrine → 条令", "doctrinal": "条令的", "principle": "原则", "principles": "原则，用于筛选与中文展示
    "procedure": "程序", "procedures": "程序", "doctrine publication": "条令出版物", # 映射 procedure → 程序", "procedures": "程序", "doctrine publication": "条令出版物，用于筛选与中文展示
    "fundamental": "基本原则", "guide": "指南", "guidance": "指导", # 映射 fundamental → 基本原则", "guide": "指南", "guidance": "指导，用于筛选与中文展示
    "theater": "战区", "area": "区域", "zone": "区域", "position": "阵地", # 映射 theater → 战区", "area": "区域", "zone": "区域", "position": "阵地，用于筛选与中文展示
    "enemy": "敌方", "friendly": "友方", "threat": "威胁", "risk": "风险", # 映射 enemy → 敌方", "friendly": "友方", "threat": "威胁", "risk": "风险，用于筛选与中文展示
    "decision": "决策", "plan": "计划", "planning": "计划制定", "execution": "执行", # 映射 decision → 决策", "plan": "计划", "planning": "计划制定", "execution": "执行，用于筛选与中文展示
    "effect": "效果", "effects": "效果", "outcome": "结果", "goal": "目的",  # 处理目标
    "information": "信息", "knowledge": "知识", "communication": "通信",  # 处理信息
    "system": "系统", "network": "网络", "logistics": "后勤", "supply": "补给", # 映射 system → 系统", "network": "网络", "logistics": "后勤", "supply": "补给，用于筛选与中文展示
    "maintenance": "维护", "transportation": "运输", "engineering": "工程", # 映射 maintenance → 维护", "transportation": "运输", "engineering": "工程，用于筛选与中文展示
    "protection": "防护", "survivability": "生存力", "lethality": "杀伤力", # 映射 protection → 防护", "survivability": "生存力", "lethality": "杀伤力，用于筛选与中文展示
    "coordination": "协同", "cooperation": "合作", "integration": "一体化", # 映射 coordination → 协同", "cooperation": "合作", "integration": "一体化，用于筛选与中文展示
    "synchronization": "同步", "flexibility": "灵活性", "initiative": "主动权", # 映射 synchronization → 同步", "flexibility": "灵活性", "initiative": "主动权，用于筛选与中文展示
    "mass": "集中", "economy": "节约", "security": "安全", "surprise": "突然性", # 映射 mass → 集中", "economy": "节约", "security": "安全", "surprise": "突然性，用于筛选与中文展示
    "simplicity": "简明", "credibility": "可信性", "deterrence": "威慑", # 映射 simplicity → 简明", "credibility": "可信性", "deterrence": "威慑，用于筛选与中文展示
    "training": "训练", "readiness": "战备", "deployment": "部署", "employment": "运用",  # 处理训练
    "phase": "阶段", "step": "步骤", "process": "过程", "method": "方法", # 映射 phase → 阶段", "step": "步骤", "process": "过程", "method": "方法，用于筛选与中文展示
    "responsibility": "职责", "authority": "权限", "accountability": "责任", # 映射 responsibility → 职责", "authority": "权限", "accountability": "责任，用于筛选与中文展示
    "relationship": "关系", "environment": "环境", "condition": "条件", # 映射 relationship → 关系", "environment": "环境", "condition": "条件，用于筛选与中文展示
    "characteristic": "特性", "attribute": "属性", "requirement": "需求", # 映射 characteristic → 特性", "attribute": "属性", "requirement": "需求，用于筛选与中文展示
    "capabilities": "能力", "tasks": "任务", "levels": "层级", "warfare": "战争", # 映射 capabilities → 能力", "tasks": "任务", "levels": "层级", "warfare": "战争，用于筛选与中文展示
    "land": "陆上", "air": "空中", "ground": "地面", "joint": "联合", # 映射 land → 陆上", "air": "空中", "ground": "地面", "joint": "联合，用于筛选与中文展示
    "combined": "合成", "expeditionary": "远征", "campaign": "战役", # 映射 combined → 合成", "expeditionary": "远征", "campaign": "战役，用于筛选与中文展示
    "battle": "战斗", "engagement": "交战", "attack": "攻击", "delay": "迟滞", # 映射 battle → 战斗", "engagement": "交战", "attack": "攻击", "delay": "迟滞，用于筛选与中文展示
    "withdraw": "撤退", "relief": "解围", "occupy": "占领", "secure": "确保", # 映射 withdraw → 撤退", "relief": "解围", "occupy": "占领", "secure": "确保，用于筛选与中文展示
    "destroy": "摧毁", "neutralize": "压制", "suppress": "压制", "fix": "牵制", # 映射 destroy → 摧毁", "neutralize": "压制", "suppress": "压制", "fix": "牵制，用于筛选与中文展示
}
_ZH_EN = {v.strip(): k for k, v in _EN_ZH.items() if v.strip() and v.strip() != k}  # 设定 _ZH_EN：数据条目

# 模块级降级链单例（复用熔断器/信号量；rule_text_fn 从 messages 解析上下文）
_provider: DegradedProvider | None = None


def _get_provider() -> DegradedProvider: # 调用 _get_provider：执行对应业务步骤
    global _provider # 按业务契约完成当前步骤处理
    if _provider is None:  # 条件判定：_provider is None:，命中后进入对应处理分支
        _provider = DegradedProvider(rule_text_fn=_rule_text_from_messages) # 调用 DegradedProvider：执行对应业务步骤
    return _provider # 返回当前计算或渲染结果


def _rule_text_from_messages(messages: list[dict]) -> tuple[str, float]: # 调用 _rule_text_from_messages：执行对应业务步骤
    """规则兜底：从 system 消息解析 target_lang 与术语表，翻译 user 末条原文。"""
    system = "" # 设定 system：保存当前步骤处理结果
    source = "" # 设定 source：保存当前步骤处理结果
    for m in messages:  # 遍历处理：m in messages:，逐项执行下方逻辑
        if m.get("role") == "system":  # 条件判定：角色，命中后进入对应处理分支
            system = m.get("content", "") # 调用 get：按键读取字段值
        elif m.get("role") == "user":  # 条件判定：角色，命中后进入对应处理分支
            source = m.get("content", "") # 调用 get：按键读取字段值
    match = re.search(r"TARGET_LANG=(\w+)", system) # 调用 search：执行对应业务步骤
    target = match.group(1) if match else "zh" # 调用 group：执行对应业务步骤
    term_map: dict[str, str] = {} # 接口入参 term_map，由调用方按契约传入
    for line in system.splitlines():  # 遍历处理：line in system.splitlines():，逐项执行下方逻辑
        if " => " in line:  # 条件判定：" => " in line:，命中后进入对应处理分支
            en, zh = line.split(" => ", 1) # 调用 split：执行对应业务步骤
            term_map[en.strip().lower()] = zh.strip() # 调用 strip：执行对应业务步骤
    return translate_text(source, target, term_map) # 调用 translate_text：执行对应业务步骤


def _load_term_dict(db: Session) -> dict[str, str]: # 调用 _load_term_dict：执行对应业务步骤
    """从术语库加载 en→zh canonical 映射（definition 含中文时取中文名）。"""
    mapping: dict[str, str] = {} # 接口入参 mapping，由调用方按契约传入
    for r in db.execute(text("SELECT canonical, language, definition FROM term WHERE deleted_at IS NULL")):  # 遍历处理：软删除时间、权威定义、运行术语库，逐项执行下方逻辑
        en, lang, definition = r[0], r[1], r[2]  # 设定 权威定义：权威定义
        if lang == "en" and definition and any("\u4e00" <= c <= "\u9fff" for c in definition):  # 条件判定：权威定义，命中后进入对应处理分支
            mapping[en.strip().lower()] = definition.strip() # 传入或设定 对应字段：权威定义
    return mapping # 返回当前计算或渲染结果


def translate_text(text: str, target_lang: str, term_map: dict[str, str] | None = None) -> tuple[str, float]: # 调用 translate_text：执行对应业务步骤
    """规则翻译：术语/词典逐词替换 + 保持原句结构。返回 (译文, 置信度)。

    这是可审计的降级兜底通道；正式译文由人工在译文管理中校对批准。
    """
    term_map = term_map or {} # 设定 term_map：保存当前步骤处理结果
    result = text  # 设定 结果：结果
    hits = 0 # 设定 hits：保存当前步骤处理结果
    total_tokens = 0 # 设定 total_tokens：保存当前步骤处理结果
    if target_lang == "zh":  # 条件判定：target_lang == "zh":，命中后进入对应处理分支
        phrases = sorted({**_EN_ZH, **term_map}.items(), key=lambda kv: -len(kv[0]))  # 设定 phrases：数据条目
        for en, zh in phrases:  # 遍历处理：en, zh in phrases:，逐项执行下方逻辑
            if not en or len(en) < 2:  # 条件判定：not en or len(en) < 2:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            pattern = re.compile(r"\b" + re.escape(en) + r"\b", re.IGNORECASE) # 调用 escape：执行对应业务步骤
            matches = list(pattern.finditer(result))  # 设定 matches：结果
            if matches:  # 条件判定：matches:，命中后进入对应处理分支
                hits += len(matches) # 调用 len：获取集合长度
                result = pattern.sub(zh, result)  # 接收结果入参，供本步骤按该维度处理
        result = re.sub(r"\s{2,}", " ", result).strip()  # 接收结果入参，供本步骤按该维度处理
        total_tokens = max(1, len(re.findall(r"\b\w+\b", text))) # 调用 findall：执行对应业务步骤
        confidence = round(min(0.85, 0.35 + hits / total_tokens), 3)  # 设定 置信度：置信度
        return result + ("\n【规则译文·待人工校对】" if result != text else ""), confidence  # 返回置信度、结果，作为本步骤输出
    else:  # 兜底分支：上述条件均未命中时执行
        for zh, en in sorted(_ZH_EN.items(), key=lambda kv: -len(kv[0])):  # 遍历处理：数据条目，逐项执行下方逻辑
            if zh in result:  # 条件判定：结果，命中后进入对应处理分支
                hits += result.count(zh)  # 设定 hits +：结果
                result = result.replace(zh, en)  # 接收结果入参，供本步骤按该维度处理
        total_tokens = max(1, len(re.findall(r"[\u4e00-\u9fff]+", text))) # 调用 findall：执行对应业务步骤
        confidence = round(min(0.85, 0.35 + hits / total_tokens), 3)  # 设定 置信度：置信度
        return result + ("\n[rule translation - review required]" if result != text else ""), confidence  # 返回译文、置信度、结果，作为本步骤输出


def _build_messages(source_text: str, src_lang: str, target_lang: str, # 调用 _build_messages：执行对应业务步骤
                    term_map: dict[str, str]) -> list[dict]: # 字段 term_map，定义数据结构契约
    """构造翻译提示词：角色 + 术语表约束 + 目标语言标记（供规则通道解析）。"""
    lang_name = {"zh": "中文", "en": "英文"}.get(target_lang, target_lang) # 调用 get：按键读取字段值
    src_name = {"zh": "英文", "en": "中文"}.get(src_lang, src_lang) # 调用 get：按键读取字段值
    # 术语表：优先高置信术语，限制条数避免提示词过长
    term_lines = [f"{en} => {zh}" for en, zh in sorted(term_map.items(), key=lambda kv: -len(kv[0]))[:80]]
    glossary = "\n".join(term_lines) if term_lines else "（无术语表，按军事条令通用译法）" # 调用 join：执行对应业务步骤
    system = ( # 设定 system：保存当前步骤处理结果
        "你是军事条令翻译专家。请将下列{src}文本翻译为{lang}。\n" # 按业务契约完成当前步骤处理
        "要求：\n"  # 处理"要求：\n"
        "1. 忠实原文、术语规范、语句通顺，不添加原文没有的内容。\n" # 按业务契约完成当前步骤处理
        "2. 严格使用下方术语对照表中的译法（左侧原文→右侧译文），保持术语一致。\n" # 按业务契约完成当前步骤处理
        "3. 仅输出译文正文，不要解释、不要标注、不要 markdown 围栏。\n" # 按业务契约完成当前步骤处理
        "4. 保留原文中的编号（如 ART 1.2.3）、缩写与标点结构。\n" # 按业务契约完成当前步骤处理
        "5. 必须使用简体中文汉字，禁止使用繁体字。\n\n" # 按业务契约完成当前步骤处理
        "术语对照表：\n{glossary}\n\n" # 按业务契约完成当前步骤处理
        "TARGET_LANG={target}" # 传入 "TARGET_LANG 参数
    ).format(src=src_name, lang=lang_name, glossary=glossary, target=target_lang) # 调用 format：按模板格式化文本
    return [ # 返回当前计算或渲染结果
        {"role": "system", "content": system},  # 处理角色
        {"role": "user", "content": source_text},  # 处理角色
    ]


def generate(db: Session, *, document_id: int, version_id: int | None,  # 定义 generate：文档归属、版本归属
             target_lang: str, method: str, limit: int, user_id: int, user_name: str) -> dict:  # 处理操作人名称、操作人标识、分页上限
    """批量生成段落译文（幂等 upsert by para+target_lang）。

    method='rule' 强制离线规则通道；否则走配置的三价降级链。
    """
    doc = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM document WHERE id=:id AND deleted_at IS NULL"), {"id": document_id}  # 设定 浏览器文档对象：文档归属、软删除时间
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    if version_id is None:  # 条件判定：版本归属，命中后进入对应处理分支
        v = db.execute( # 调用 execute：执行数据库语句
            text("SELECT id FROM document_version WHERE document_id=:d "  # 设定 文档版本表、文档归属：文档版本表、文档归属
                 "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}  # 处理文档归属
        ).first() # 调用 first：执行对应业务步骤
        if not v:  # 条件判定：not v:，命中后进入对应处理分支
            raise BadRequestError("文档无版本，请先导入")  # 抛出异常：BadRequestError("文档无版本，请先导入")，中止当前流程并向上层传播
        version_id = int(v[0])  # 设定 版本归属：版本归属
    paragraphs, _ = document_repo.list_paragraphs(db, version_id, None, limit, 0)  # 设定 paragraphs, _：文档仓储、版本归属、分页上限
    if not paragraphs:  # 条件判定：not paragraphs:，命中后进入对应处理分支
        raise BadRequestError("无段落可翻译，请先解析分段")  # 抛出异常：BadRequestError("无段落可翻译，请先解析分段")，中止当前流程并向上层传播

    term_map = _load_term_dict(db) # 调用 _load_term_dict：执行对应业务步骤
    src_lang = "zh" if doc.get("language") == "zh" else "en" # 调用 get：按键读取字段值
    if target_lang == src_lang:  # 条件判定：target_lang == src_lang:，命中后进入对应处理分支
        target_lang = "zh" if src_lang == "en" else "en" # 设定 target_lang：保存当前步骤处理结果

    force_rule = str(method).lower() == "rule"  # 设定 force_rule：规则通道
    provider = _get_provider() # 调用 _get_provider：执行对应业务步骤
    generated = 0 # 设定 generated：保存当前步骤处理结果
    conf_total = 0.0 # 设定 conf_total：保存当前步骤处理结果
    channels: dict[str, int] = {} # 接口入参 channels，由调用方按契约传入
    degraded_samples: list[list[str]] = [] # 接口入参 degraded_samples，由调用方按契约传入
    model_used: str | None = None # 接口入参 model_used，由调用方按契约传入

    for p in paragraphs:  # 遍历处理：p in paragraphs:，逐项执行下方逻辑
        if not p["text"].strip():  # 条件判定：not p["text"].strip():，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if force_rule:  # 条件判定：force_rule:，命中后进入对应处理分支
            translated, conf = translate_text(p["text"], target_lang, term_map) # 调用 translate_text：执行对应业务步骤
            channel, degraded, model = "rule", [], "builtin-dict"  # 设定 降级通道、模型：规则通道
            method_val = "rule"  # 设定 method_val：规则通道
        else:  # 兜底分支：上述条件均未命中时执行
            messages = _build_messages(p["text"], src_lang, target_lang, term_map) # 调用 _build_messages：执行对应业务步骤
            env = provider.complete_text(messages) # 调用 complete_text：执行对应业务步骤
            translated, conf = env.text, env.confidence # 传入或设定 对应字段：置信度
            channel = env.meta.get("channel_used", "rule")  # 设定 channel：规则通道
            degraded = env.meta.get("degraded_from", [])  # 设定 降级通道：降级通道
            model = env.meta.get("model")  # 接收模型入参，供本步骤按该维度处理
            # LLM 通道补“待人工校对”提示（规则通道 translate_text 已自带）
            if channel != "rule":
                translated = translated.rstrip() + "\n【AI译文·待人工校对】" # 调用 rstrip：执行对应业务步骤
            # DB 的 method 列只允许 rule/llm/manual 三类
            method_val = "rule" if channel == "rule" else "llm"
            if len(degraded_samples) < 3 and degraded:  # 条件判定：降级通道，命中后进入对应处理分支
                degraded_samples.append(list(degraded))  # 执行调用：降级通道
        repo.upsert_translation( # 调用 upsert_translation：执行对应业务步骤
            db, document_id=document_id, version_id=version_id, para_id=p["id"],  # 设定 文档归属：文档归属、版本归属
            source_lang=src_lang, target_lang=target_lang, source_text=p["text"], # 设定 source_lang：保存当前步骤处理结果
            translated_text=translated, method=method_val, confidence=conf, user_id=user_id,  # 设定 translated_text：置信度、操作人标识
            channel=channel, degraded_from=degraded, model=model,  # 设定 channel：降级通道、模型
        )
        generated += 1 # 传入 generated + 参数
        conf_total += conf # 传入 conf_total + 参数
        channels[channel] = channels.get(channel, 0) + 1 # 调用 get：按键读取字段值
        if model:  # 条件判定：模型，命中后进入对应处理分支
            model_used = model  # 设定 model_used：模型

    primary_channel = max(channels, key=channels.get) if channels else "rule"  # 设定 primary_channel：规则通道
    result = {  # 设定 结果：结果
        "documentId": document_id, "versionId": version_id, "targetLang": target_lang,  # 处理文档归属、版本归属、文档标识、版本标识
        "generated": generated, "avgConfidence": round(conf_total / max(1, generated), 3), # 映射 generated → generated, "avgConfidence": round(conf_total / max(1, generated), 3)，用于筛选与中文展示
        "method": "rule" if force_rule else "auto",  # 处理规则通道
        "channel": primary_channel, # 映射 channel → primary_channel，用于筛选与中文展示
        "channelBreakdown": channels, # 映射 channelBreakdown → channels，用于筛选与中文展示
        "degradedFrom": degraded_samples, # 映射 degradedFrom → degraded_samples，用于筛选与中文展示
        "model": model_used,  # 处理模型
    }
    audit_service.record(  # 记录审计：审计服务
        db, user_id, user_name, "translation_generate", "document",  # 处理操作人名称、浏览器文档对象、操作人标识
        resource_id=str(document_id),  # 设定 resource_id：文档归属
        after={**result, "breakerStates": provider.breaker_states()},  # 设定 after：结果
        clearance=doc["classification"],  # 设定 密级权限：密级
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出

"""全系统统一中英双语字典与图谱标签服务（M43）。

产品口径：系统面向中文用户，图谱与入口不得只给英文。中文资源分两级：
- 结构层（分区、关系契约、节点类型、规范强度、极性）100% 权威中英对照；
- 内容层（实例/本体原名）只用标准术语集、L0 数据组、译名覆盖字典与开源军语词典中
  确有汉字译名的条目回填，未命中时显示「中文结构类型 · English 原文」，
  绝不臆造机翻，保留英文原文供逐字证据追溯与译名复核。
"""
from __future__ import annotations  # 延迟注解求值，兼容低版本 Python

import json  # 解析本地权威译名覆盖字典
import re  # 归一英文词形与判定汉字
from pathlib import Path  # 定位交付包内词典文件
from typing import Any  # 类型注解

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

ROOT = Path(__file__).resolve().parents[3]  # 项目根目录
DATA_DIR = ROOT / "data"  # 权威词典目录

# DM2 12 类数据组 + 领域任务，中文名与 L0 本体定义一致
DATA_GROUP_ZH: dict[str, str] = {
    "Goals": "目标", "Capability": "能力", "Activities": "活动", "Performer": "执行者",  # 目标/能力/活动/执行者
    "Services": "服务", "ResourceFlows": "资源流", "InformationAndData": "信息与数据",  # 服务/资源流/信息与数据
    "Project": "项目", "TrainingSkillEducation": "训练技能教育", "Rules": "规则",  # 项目/训练技能教育/规则
    "Measures": "度量", "Locations": "位置", "Task": "领域任务",  # 度量/位置/领域任务
    "Organization": "组织",  # L1 领域本体中的组织维度（与 DM2 Performer 区分展示）
}

# M44：L1 单数标签 → DM2 权威数据组归一化别名，消除领域筛选重复按钮
DATA_GROUP_ALIAS: dict[str, str] = {
    "Activity": "Activities", "Rule": "Rules", "Location": "Locations",  # 单数 → 复数权威名
    "Measure": "Measures", "ResourceFlow": "ResourceFlows",  # 单数 → 复数权威名
}


def canonical_group(code: str | None) -> str:  # 归一数据组别名
    """把 L1 单数标签归一到 DM2 12 类权威数据组，未知码原样返回。"""
    key = str(code or "").strip()  # 去空白
    return DATA_GROUP_ALIAS.get(key, key)  # 命中别名则归一

# 非 R 码的工程关系中文名（本体边、实例挂接与规定级链路）
ENGINEERING_RELATION_ZH: dict[str, str] = {
    "belongs_to": "属于", "instance_of": "实例化为", "instance_of_task": "归属任务",  # 实例挂接关系
    "subtask_of": "上级任务", "maps_to_foundation": "映射到基础本体", "realizes": "实现",  # 任务与术语关系
    "CO_OCCUR": "同段共现", "stated_in": "出自条令", "statement_anchor": "锚定实例",  # 规定级来源与锚点
    "statement_ontology": "锚定本体", "refines": "细化", "related": "关联",  # 规定间语义关系
    "co_occur": "同段共现", "same_task": "同任务", "same_document": "同文档",  # 兼容历史关系码
}

# 节点类型、规范强度与极性中英对照
KIND_ZH: dict[str, str] = {
    "ontology": "基础本体", "task": "领域任务", "instance": "知识实例", "term": "术语",  # 四类基础节点
    "statement": "条令规定", "document": "条令来源",  # M42 规定级节点
}
STRENGTH_ZH: dict[str, str] = {
    "mandatory": "强制", "recommended": "建议", "permissive": "允许",  # 强制/建议/允许
    "prohibitive": "禁止", "unspecified": "未明示",  # 禁止/未明示
}
POLARITY_ZH: dict[str, str] = {"positive": "肯定", "negative": "否定", "neutral": "中性"}  # 极性


def _norm(s: str | None) -> str:  # 归一英文表面形式
    """小写、压缩空白并对常见复数做轻量归一，用于权威词典匹配。"""
    s = re.sub(r"\s+", " ", str(s or "").strip().lower())  # 压缩空白
    if len(s) > 5 and s.endswith("ies"):  # 复数 y→ies
        return s[:-3] + "y"  # 还原词干
    if len(s) > 5 and s.endswith("es"):  # 复数 -es
        return s[:-2]  # 还原词干
    if len(s) > 5 and s.endswith("s") and not s.endswith("ss"):  # 普通复数 -s
        return s[:-1]  # 还原词干
    return s  # 返回原词


def _has_cjk(s: str | None) -> bool:  # 判定是否含真实汉字
    """只接受确有汉字译名的条目，防止英文原样写入中文主名。"""
    return bool(re.search(r"[\u3400-\u9fff]", str(s or "")))  # 命中任一汉字


def _load_json_dict(filename: str) -> dict:  # 读取本地权威词典
    """读取交付包内确定性中英词典，缺失时返回空字典不阻断服务。"""
    path = DATA_DIR / filename  # 词典路径
    if not path.exists():  # 文件缺失
        return {}  # 空字典兜底
    try:  # 容错解析
        data = json.loads(path.read_text(encoding="utf-8"))  # 读取 JSON
        return data if isinstance(data, dict) else {}  # 仅接受字典结构
    except (ValueError, OSError):  # 解析或读取失败
        return {}  # 降级为空字典


def authoritative_zh_map(db: Session) -> dict[str, str]:  # 合并权威英→中词典
    """汇总标准术语集、L0 本体、译名覆盖字典与开源军语词典，全部带来源可追溯。"""
    mapping: dict[str, str] = {}  # 归一英文 → 权威中文译名

    def put(en: Any, zh: Any) -> None:  # 写入一条权威映射
        key, val = _norm(str(en or "")), str(zh or "").strip()  # 归一键与值
        if key and val and _has_cjk(val):  # 仅收有汉字译名
            mapping.setdefault(key, val)  # 先命中优先，保证稳定

    # 1) L0 12 类数据组中文名优先，保证分区标题权威一致
    for en, zh in DATA_GROUP_ZH.items():  # 遍历数据组
        put(en, zh)  # 写入数据组双语

    # 2) 标准术语集：已批准中文主名与英文名
    for zh, en in db.execute(text(  # 读取标准术语
        "SELECT canonical_zh, canonical_en FROM standard_term "
        "WHERE canonical_en IS NOT NULL AND canonical_zh IS NOT NULL"
    )).all():  # 取得行
        put(en, zh)  # 写入映射

    # 3) 本体节点：中文标签与英文标签
    for zh, en in db.execute(text(  # 读取本体节点
        "SELECT label_zh, label_en FROM ontology_node "
        "WHERE label_en IS NOT NULL AND label_zh IS NOT NULL"
    )).all():  # 取得行
        put(en, zh)  # 写入映射

    # 4) 本地权威译名覆盖字典（1082 条人工复核口径）
    for en, zh in _load_json_dict("zh_label_overrides.json").items():  # 遍历覆盖字典
        put(en, zh)  # 写入映射

    # 5) 开源军语词典（638 词，多来源留痕，仅取已有中文译名）
    for en, item in _load_json_dict("open_glossary_zh.json").items():  # 遍历开源词典
        trans = item.get("translations") if isinstance(item, dict) else None  # 取译名列表
        if isinstance(trans, list) and trans:  # 有译名
            put(en, trans[0])  # 取首个译名

    return mapping  # 返回合并后的权威映射


def dictionary(db: Session) -> dict:  # 构建全量双语字典
    """返回关系、数据组、节点类型、强度/极性与权威英中译名字典，供 API 与前端共用。"""
    rels: dict[str, dict[str, str]] = {}  # 关系码 → 中英对照
    for code, zh, en in db.execute(text(  # 读取 39 条 DM2 关系契约
        "SELECT code, name_zh, name_en FROM relation_contract WHERE deleted_at IS NULL"
    )).all():  # 取得关系
        rels[str(code)] = {"zh": str(zh or code), "en": str(en or code)}  # 写入权威关系
    for code, zh in ENGINEERING_RELATION_ZH.items():  # 补充工程关系
        rels.setdefault(code, {"zh": zh, "en": code})  # 不覆盖契约权威名
    groups = {k: {"zh": v, "en": k} for k, v in DATA_GROUP_ZH.items()}  # 数据组对照
    kinds = {k: {"zh": v, "en": k} for k, v in KIND_ZH.items()}  # 节点类型对照
    strengths = {k: {"zh": v, "en": k} for k, v in STRENGTH_ZH.items()}  # 规范强度对照
    polarities = {k: {"zh": v, "en": k} for k, v in POLARITY_ZH.items()}  # 极性对照
    return {  # 返回统一字典
        "relations": rels, "dataGroups": groups, "kinds": kinds,  # 关系/分组/类型
        "strengths": strengths, "polarities": polarities,  # 强度与极性
        "instanceZh": authoritative_zh_map(db),  # 权威英→中内容译名
    }  # 结束字典


def relation_label(code: str | None, dic: dict) -> dict[str, str]:  # 关系码中英标签
    """返回关系的中文名、英文名与并列显示文本；未知码保留原码可诊断。"""
    key = str(code or "")  # 关系码
    item = dic.get("relations", {}).get(key)  # 命中字典
    if item:  # 已知关系
        return {"zh": item["zh"], "en": item["en"],  # 中英名称
                "display": f"{item['zh']}（{item['en']}）"}  # 并列显示
    return {"zh": key or "关系", "en": key or "relation", "display": key or "关系"}  # 未知码兜底


def data_group_label(code: str | None, dic: dict) -> dict[str, str]:  # 数据组中英标签
    """返回 DM2 数据组的中文名、英文名与并列显示文本。"""
    key = canonical_group(code)  # M44：先归一 L1 单数别名
    item = dic.get("dataGroups", {}).get(key)  # 命中字典
    if item:  # 已知分组
        return {"zh": item["zh"], "en": item["en"],  # 中英名称
                "display": f"{item['zh']}（{item['en']}）"}  # 并列显示
    return {"zh": key or "未分组", "en": key or "ungrouped", "display": key or "未分组"}  # 兜底


def bilingual_node_label(label: str | None, label_en: str | None,
                         group: str | None, dic: dict, kind: str | None = None) -> str:  # 节点中英并列标签
    """优先级：权威中文译名（中文（English））→ 中文结构组 · English 原文 → 中文结构类型前缀。"""
    zh_map = dic.get("instanceZh", {})  # 权威译名表
    en = str(label_en or "").strip()  # 英文原文
    zh = str(label or "").strip()  # 中文主名
    primary_en = en or (zh if not _has_cjk(zh) else "")  # 取英文原文
    canon = zh_map.get(_norm(primary_en)) if primary_en else None  # 权威译名命中
    if canon:  # 有权威中文译名
        text = f"{canon}（{primary_en}）" if primary_en and canon != primary_en and primary_en.lower() not in canon.lower() else canon  # 中英并列且不重复
    elif _has_cjk(zh):  # 已是中文标签
        text = f"{zh}（{en}）" if en and en != zh and en.lower() not in zh.lower() else zh  # 中文优先并列英文
    else:  # 未命中译名
        group_zh = data_group_label(group, dic)["zh"]  # 中文结构组
        text = f"{group_zh} · {primary_en}" if primary_en and group_zh != "未分组" else (primary_en or zh or "未命名节点")
    prefix = KIND_ZH.get(str(kind or ""), "")  # 节点类型中文前缀
    if prefix and not text.startswith(prefix) and (not _has_cjk(text) or kind in ("statement", "document")):
        return f"{prefix} · {text}"  # 保证结构层 100% 中文可见
    return text  # 返回中英并列标签


def decorate_graph(graph: dict, dic: dict) -> dict:  # 为图谱节点与边补齐双语展示字段
    """原地补齐节点 displayLabel/labelZh/dataGroupZh 与边 relationZh/relationEn。"""
    for n in graph.get("nodes", []):  # 遍历节点
        group = canonical_group(n.get("dataGroup"))  # M44：归一权威数据组
        n["dataGroup"] = group  # 统一筛选口径
        dg = data_group_label(group, dic)  # 数据组双语
        n["dataGroupZh"] = dg["zh"]  # 中文数据组
        n["dataGroupEn"] = dg["en"]  # 英文数据组
        n["labelZh"] = n.get("label") if _has_cjk(n.get("label")) else dg["zh"]  # 中文标签
        if n.get("kind") == "statement":  # 规定级节点：中文结构前缀 + 英文五槽摘要，避免整句过长
            n["displayLabel"] = f"条令规定 · {n.get('label') or ''}"[:120]  # 中英并列规定摘要
        else:  # 其余节点按权威译名与结构组生成中英并列标签
            n["displayLabel"] = bilingual_node_label(  # 中英并列标签
                n.get("label"), n.get("labelEn"), group, dic, n.get("kind"))  # 标签、分组与类型
    for e in graph.get("edges", []):  # 遍历边
        rl = relation_label(e.get("relation"), dic)  # 关系双语
        e["relationZh"] = rl["zh"]  # 中文关系名
        e["relationEn"] = rl["en"]  # 英文关系名
        e["relationDisplay"] = rl["display"]  # 并列关系名
    graph["dictionary"] = {k: dic[k] for k in (  # 返回精简字典，供前端图例与筛选
        "relations", "dataGroups", "kinds", "strengths", "polarities")}  # 剔除大体积内容译名表
    return graph  # 返回增强后的图谱


def backfill_instance_labels(db: Session) -> dict:  # 回填实例权威中文主名
    """把命中权威词典的实例中文名写入 instance.label，英文原文保留在 label_en。"""
    dic = dictionary(db)  # 加载统一字典
    zh_map = dic.get("instanceZh", {})  # 权威英→中映射
    rows = db.execute(text(  # 读取全部有效实例
        "SELECT id, label, label_en FROM instance WHERE deleted_at IS NULL"
    )).all()  # 取得实例
    updated = 0  # 回填计数
    for iid, label, label_en in rows:  # 逐条处理
        original = str(label_en or label or "").strip()  # 保留英文原文
        zh = zh_map.get(_norm(original)) or zh_map.get(_norm(label))  # 命中权威译名
        if not zh or str(label or "").strip() == zh:  # 无译名或已是中文
            continue  # 不臆造、不重复写
        db.execute(text(  # 回填中文主名与英文原文
            "UPDATE instance SET label=:zh, label_en=:en, updated_at=CURRENT_TIMESTAMP WHERE id=:i"
        ), {"zh": zh, "en": original or str(label), "i": int(iid)})  # 绑定参数
        updated += 1  # 累计回填
    db.commit()  # 原子提交
    return {"updated": updated, "bilingualTerms": len(zh_map)}  # 返回统计

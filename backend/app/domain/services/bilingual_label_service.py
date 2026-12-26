"""知识实例中文标准名回填服务（M38）。

背景：JP 1-02 引接的 3479 条军语只有英文原文，standard_term.canonical_zh
目前仅 278 条具备真实中文译名，其余同名字段与英文一致。英文条令抽取出的
知识实例若直接以英文原文作为中文 label，中文界面会出现大量英文碎片。

本服务只用标准术语集中"确有中文译名"的权威条目回填实例中文主名：
- 归一匹配 canonical_en / label_en → canonical_zh；
- 英文原文保留在 label_en，证据锚点与引文不改写；
- 没有权威中文译名的实例保留英文原文，绝不臆造或调用低置信度机翻覆盖。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import re  # 归一英文大小写与空白
from collections import defaultdict  # 合并多来源同义英文

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型


def _norm(s: str | None) -> str:
    """归一英文表面形式：小写、压缩空白。"""
    return re.sub(r"\s+", " ", str(s or "").strip().lower())  # 返回归一结果


def _has_cjk(s: str | None) -> bool:
    """判断是否为真实中文译名，避免把英文原样填入中文主名。"""
    return bool(re.search(r"[\u3400-\u9fff]", str(s or "")))  # 命中任一汉字即视为中文


def _zh_map(db: Session) -> dict[str, str]:
    """从标准术语集加载权威英→中映射，只保留有真实中文译名的条目。"""
    rows = db.execute(text(  # 读取双语标准术语
        "SELECT canonical_zh, canonical_en FROM standard_term "  # 中文主名与英文主名
        "WHERE canonical_en IS NOT NULL AND canonical_zh IS NOT NULL"  # 排除空值
    )).all()  # 取得所有行
    mapping: dict[str, str] = {}  # 归一英文 → 中文译名
    for zh, en in rows:  # 遍历术语
        if not _has_cjk(zh):  # 无真实中文译名则跳过
            continue  # 不用英文伪填中文
        key = _norm(en)  # 归一英文
        if key and key not in mapping:  # 首次命中优先，保证稳定
            mapping[key] = str(zh).strip()  # 写入权威中文译名
    return mapping  # 返回映射


def _authoritative_map(db: Session) -> dict[str, str]:
    """兼容入口：委托统一权威双语字典，供历史调用方复用。"""
    from app.domain.services import bilingual_dict_service as bds  # M43：统一权威双语字典
    return bds.authoritative_zh_map(db)  # 返回统一映射


def backfill(db: Session) -> dict:
    """把有权威中文译名的实例回填中文 label，原文保留至 label_en。"""
    from app.domain.services import bilingual_dict_service as bds  # M43：统一权威双语字典
    return bds.backfill_instance_labels(db)  # 复用统一词典与回填口径


def ensure(db: Session) -> dict:
    """幂等自举入口；与新文档导入链路共用，不改写证据与关系。"""
    return backfill(db)  # 复用回填逻辑

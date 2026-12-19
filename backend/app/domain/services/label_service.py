"""中文主名称服务：英文来源 → 稳定中文译名。

中文译名来自 backend/data/zh_label_overrides.json（由 scripts/translate_labels.py
一次性生成并提交），运行时不依赖外部 AI 服务，确保领域本体稳定。
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_OVERRIDE_PATH = Path(__file__).resolve().parents[2] / "data" / "zh_label_overrides.json"


def has_zh(value: str | None) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in (value or ""))


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).lower()


@lru_cache(maxsize=1)
def overrides() -> dict[str, str]:
    if not _OVERRIDE_PATH.exists():
        return {}
    try:
        data = json.loads(_OVERRIDE_PATH.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    return {normalize(k): v for k, v in data.items() if isinstance(k, str) and isinstance(v, str) and has_zh(v)}


def zh_label(english: str | None, fallback: str | None = None) -> str:
    """返回中文主名称；找不到译名时按 fallback → 原文顺序退化。"""
    if has_zh(english or ""):
        return (english or "").strip()
    hit = overrides().get(normalize(english or ""))
    if hit:
        return hit
    if fallback and has_zh(fallback):
        return fallback
    return (english or fallback or "").strip()


def split_zh_en(label: str | None, english: str | None) -> tuple[str, str | None]:
    """生成 (中文主名称, 英文详情)。"""
    zh = zh_label(label or "")
    en = (english or "").strip() or (label if label and not has_zh(label) else None)
    if en and has_zh(en):
        en = None
    if zh == (label or "").strip() and not has_zh(zh):
        # 无词典命中时不伪造中文，保留原文；上层可提示人工修订
        return zh, en
    return zh, en or (None if has_zh(label or "") else (label or None))

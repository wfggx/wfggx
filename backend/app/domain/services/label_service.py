"""中文主名称服务：英文来源 → 稳定中文译名。

中文译名来自 backend/data/zh_label_overrides.json（由 scripts/translate_labels.py
一次性生成并提交），运行时不依赖外部 AI 服务，确保领域本体稳定。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
import re  # 引入 re：提供本模块所需的基础能力
from functools import lru_cache  # 引入 functools：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

_OVERRIDE_PATH = Path(__file__).resolve().parents[2] / "data" / "zh_label_overrides.json" # 定义模块级常量 _OVERRIDE_PATH，约束处理边界


def has_zh(value: str | None) -> bool: # 调用 has_zh：执行对应业务步骤
    return any("\u4e00" <= ch <= "\u9fff" for ch in (value or "")) # 调用 in：执行对应业务步骤


def normalize(value: str) -> str: # 调用 normalize：执行对应业务步骤
    return re.sub(r"\s+", " ", (value or "").strip()).lower() # 调用 lower：执行对应业务步骤


@lru_cache(maxsize=1)  # 声明装饰器 @lru_cache：附加路由、校验或缓存等横切能力
def overrides() -> dict[str, str]: # 调用 overrides：执行对应业务步骤
    if not _OVERRIDE_PATH.exists():  # 条件判定：not _OVERRIDE_PATH.exists():，命中后进入对应处理分支
        return {} # 返回当前计算或渲染结果
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        data = json.loads(_OVERRIDE_PATH.read_text(encoding="utf-8")) # 调用 read_text：读取文件内容
    except (ValueError, OSError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return {} # 返回当前计算或渲染结果
    return {normalize(k): v for k, v in data.items() if isinstance(k, str) and isinstance(v, str) and has_zh(v)}  # 返回数据条目，作为本步骤输出


def zh_label(english: str | None, fallback: str | None = None) -> str:  # 定义 zh_label：兜底通道
    """返回中文主名称；找不到译名时按 fallback → 原文顺序退化。"""
    if has_zh(english or ""):  # 条件判定：has_zh(english or ""):，命中后进入对应处理分支
        return (english or "").strip() # 调用 strip：执行对应业务步骤
    hit = overrides().get(normalize(english or "")) # 调用 normalize：执行对应业务步骤
    if hit:  # 条件判定：hit:，命中后进入对应处理分支
        return hit # 返回当前计算或渲染结果
    if fallback and has_zh(fallback):  # 条件判定：兜底通道，命中后进入对应处理分支
        return fallback  # 返回兜底通道，作为本步骤输出
    return (english or fallback or "").strip()  # 返回兜底通道，作为本步骤输出


def split_zh_en(label: str | None, english: str | None) -> tuple[str, str | None]:  # 定义 split_zh_en：中文字段标签映射
    """生成 (中文主名称, 英文详情)。"""
    zh = zh_label(label or "")  # 设定 zh：中文字段标签映射
    en = (english or "").strip() or (label if label and not has_zh(label) else None)  # 设定 en：中文字段标签映射
    if en and has_zh(en):  # 条件判定：en and has_zh(en):，命中后进入对应处理分支
        en = None # 设定 en：保存当前步骤处理结果
    if zh == (label or "").strip() and not has_zh(zh):  # 条件判定：中文字段标签映射，命中后进入对应处理分支
        # 无词典命中时不伪造中文，保留原文；上层可提示人工修订
        return zh, en
    return zh, en or (None if has_zh(label or "") else (label or None))  # 返回中文字段标签映射，作为本步骤输出

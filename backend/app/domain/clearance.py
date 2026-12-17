"""密级模型：角色 × 密级二维权限（第七篇 §权限矩阵）。

纯领域逻辑，不依赖 HTTP 框架，便于单测。
密级：0公开 / 1内部 / 2秘密 / 3机密。
"""
from __future__ import annotations

from enum import IntEnum


class Clearance(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    SECRET = 2
    CONFIDENTIAL = 3


CLEARANCE_LABELS = {0: "公开", 1: "内部", 2: "秘密", 3: "机密"}

ROLE_RANK = {"analyst": 1, "engineer": 2, "admin": 3}


def can_view(max_clearance: int, object_clearance: int) -> bool:
    """可见规则：对象密级 ≤ 用户最高密级。"""
    return object_clearance <= max_clearance


def role_at_least(role: str, required: str) -> bool:
    return ROLE_RANK.get(role, 0) >= ROLE_RANK.get(required, 99)


def visible_filter_sql(max_clearance: int, column: str = "classification") -> tuple[str, dict]:
    """生成服务端强制密级过滤的 SQL 片段，防止侧信道。"""
    return f"{column} <= :max_clearance", {"max_clearance": max_clearance}

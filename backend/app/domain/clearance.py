"""密级模型：角色 × 密级二维权限（第七篇 §权限矩阵）。

纯领域逻辑，不依赖 HTTP 框架，便于单测。
密级：0公开 / 1内部 / 2秘密 / 3机密。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from enum import IntEnum  # 引入 enum：提供本模块所需的基础能力


class Clearance(IntEnum):  # 定义类 Clearance：承载领域数据结构与行为
    PUBLIC = 0 # 定义模块级常量 PUBLIC，约束处理边界
    INTERNAL = 1 # 定义模块级常量 INTERNAL，约束处理边界
    SECRET = 2 # 定义模块级常量 SECRET，约束处理边界
    CONFIDENTIAL = 3 # 定义模块级常量 CONFIDENTIAL，约束处理边界


CLEARANCE_LABELS = {0: "公开", 1: "内部", 2: "秘密", 3: "机密"} # 定义模块级常量 CLEARANCE_LABELS，约束处理边界

ROLE_RANK = {"analyst": 1, "engineer": 2, "admin": 3} # 定义模块级常量 ROLE_RANK，约束处理边界


def can_view(max_clearance: int, object_clearance: int) -> bool:  # 定义 can_view：最高密级权限
    """可见规则：对象密级 ≤ 用户最高密级。"""
    return object_clearance <= max_clearance  # 返回最高密级权限，作为本步骤输出


def role_at_least(role: str, required: str) -> bool:  # 定义 role_at_least：角色
    return ROLE_RANK.get(role, 0) >= ROLE_RANK.get(required, 99)  # 返回角色，作为本步骤输出


def visible_filter_sql(max_clearance: int, column: str = "classification") -> tuple[str, dict]:  # 定义 visible_filter_sql：密级、最高密级权限
    """生成服务端强制密级过滤的 SQL 片段，防止侧信道。"""
    return f"{column} <= :max_clearance", {"max_clearance": max_clearance}  # 返回最高密级权限，作为本步骤输出

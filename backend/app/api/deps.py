"""依赖注入：当前用户解析、角色守卫、密级守卫。

所有受保护端点经 current_user 解析 JWT；写操作叠加 require_role/require_clearance。
密级不足统一抛 ForbiddenError（不暴露资源是否存在）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.logging import log_event, get_logger
from app.core.security import decode_token
from app.db.session import get_db
from app.domain.clearance import role_at_least

logger = get_logger(__name__)
_settings = get_settings()


@dataclass(frozen=True)
class CurrentUser:
    id: int
    username: str
    role: str
    max_clearance: int


def get_current_user(
    authorization: str | None = Header(default=None),
) -> CurrentUser:
    """从 Bearer Token 解析当前用户。"""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError("缺少认证令牌")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_token(token, expected_type="access")
    try:
        return CurrentUser(
            id=int(payload["sub"]),
            username=payload["username"],
            role=payload["role"],
            max_clearance=int(payload["max_clearance"]),
        )
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("令牌声明无效") from exc


def require_role(*roles: str) -> Callable[..., CurrentUser]:
    """角色守卫工厂：当前用户角色须在允许集合中。"""
    def _guard(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise ForbiddenError("无权限")
        return user
    return _guard


def require_role_at_least(required: str) -> Callable[..., CurrentUser]:
    """角色层级守卫：analyst < engineer < admin。"""
    def _guard(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not role_at_least(user.role, required):
            raise ForbiddenError("无权限")
        return user
    return _guard


def enforce_clearance(user: CurrentUser, object_clearance: int, action: str, resource_id: str) -> None:
    """密级守卫：越权抛 403 并写审计。"""
    if object_clearance > user.max_clearance:
        log_event(logger, 20, "越权尝试",
                  username=user.username, action=action,
                  resource_id=resource_id, object_clearance=object_clearance,
                  max_clearance=user.max_clearance)
        raise ForbiddenError("无权限")

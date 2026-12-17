"""认证领域服务：登录、令牌刷新、用户创建。

编排：user_repo（数据）+ security（密码/JWT）+ audit_service（审计）。
不依赖 HTTP 请求/响应对象。
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import security
from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError
from app.domain.services import audit_service
from app.infrastructure.repositories import user_repo


def authenticate(db: Session, username: str, password: str, ip: str | None = None) -> dict:
    """校验账号密码，签发访问/刷新令牌。"""
    user = user_repo.get_by_username(db, username)
    # 用户不存在也走一次哈希校验，降低用户名枚举侧信道
    stored_hash = user["password_hash"] if user else security.hash_password("dummy")
    if not user or not security.verify_password(password, stored_hash):
        audit_service.record(
            db, user["id"] if user else None, username, "login_failed",
            "auth", ip=ip, clearance=user["max_clearance"] if user else None,
        )
        db.commit()
        raise UnauthorizedError("用户名或密码错误")
    if not user["active"]:
        raise ForbiddenError("账号已停用")

    access = security.create_access_token(
        user["id"], user["username"], user["role"], user["max_clearance"]
    )
    refresh, refresh_hash = security.create_refresh_token(user["id"])
    # 刷新令牌只存哈希
    db.execute(
        text(
            "INSERT INTO refresh_token(user_id, token_hash, created_at, expires_at) "
            "VALUES (:uid,:th,datetime('now'),datetime('now','+7 days'))"
        ),
        {"uid": user["id"], "th": refresh_hash},
    )
    audit_service.record(
        db, user["id"], user["username"], "login", "auth",
        resource_id=str(user["id"]), clearance=user["max_clearance"], ip=ip,
    )
    db.commit()
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "Bearer",
        "expires_in": security._settings.access_token_ttl_minutes * 60,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
            "max_clearance": user["max_clearance"],
        },
    }


def create_user(
    db: Session,
    username: str,
    display_name: str,
    password: str,
    role: str,
    max_clearance: int,
    actor_id: int | None,
    actor_name: str,
) -> dict:
    """创建用户（仅管理员调用，守卫在 API 层）。"""
    if user_repo.get_by_username(db, username):
        raise ConflictError("用户名已存在")
    if role not in {"analyst", "engineer", "admin"}:
        from app.core.errors import BadRequestError
        raise BadRequestError("角色非法")
    if not 0 <= max_clearance <= 3:
        from app.core.errors import BadRequestError
        raise BadRequestError("密级必须在 0~3")
    user = user_repo.create(
        db, username, display_name, security.hash_password(password), role, max_clearance
    )
    audit_service.record(
        db, actor_id, actor_name, "user_create", "users",
        resource_id=str(user["id"]), after={"username": username, "role": role,
        "max_clearance": max_clearance}, clearance=max_clearance,
    )
    db.commit()
    return user

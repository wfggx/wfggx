"""密码哈希与 JWT（Phase 3 认证基础）。

- 密码：pbkdf2_hmac SHA-256 加盐，迭代次数来自配置，禁明文、禁 MD5。
- JWT：PyJWT，访问令牌短时效(30min)，刷新令牌长时效(7d)，声明含 role/max_clearance。
- 令牌不存 localStorage 的要求由前端负责；服务端仅签发与校验。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.core.config import get_settings
from app.core.errors import UnauthorizedError

_settings = get_settings()


# ---------------- 密码哈希 ----------------

def hash_password(password: str, iterations: int | None = None) -> str:
    """返回 pbkdf2_sha256$iterations$salt_b64$hash_b64。"""
    iters = iterations or _settings.password_hash_iterations
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return "pbkdf2_sha256${}${}${}".format(
        iters,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, iters, salt_b64, hash_b64 = encoded.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), base64.b64decode(salt_b64), int(iters)
        )
        return hmac.compare_digest(digest, base64.b64decode(hash_b64))
    except (ValueError, TypeError):
        return False


# ---------------- JWT ----------------

def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(
    user_id: int, username: str, role: str, max_clearance: int,
    ttl_minutes: int | None = None,
) -> str:
    now = _now()
    ttl = ttl_minutes or _settings.access_token_ttl_minutes
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "max_clearance": max_clearance,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=ttl),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, _settings.jwt_secret, algorithm=_settings.jwt_algorithm)


def create_refresh_token(user_id: int) -> tuple[str, str]:
    """返回 (token, token_hash)。服务端只存 hash，不存原文。"""
    now = _now()
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(days=_settings.refresh_token_ttl_days),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, _settings.jwt_secret, algorithm=_settings.jwt_algorithm)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token, _settings.jwt_secret, algorithms=[_settings.jwt_algorithm]
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("令牌已过期") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("令牌无效") from exc
    if payload.get("type") != expected_type:
        raise UnauthorizedError("令牌类型错误")
    return payload

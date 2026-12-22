"""密码哈希与 JWT（Phase 3 认证基础）。

- 密码：pbkdf2_hmac SHA-256 加盐，迭代次数来自配置，禁明文、禁 MD5。
- JWT：PyJWT，访问令牌短时效(30min)，刷新令牌长时效(7d)，声明含 role/max_clearance。
- 令牌不存 localStorage 的要求由前端负责；服务端仅签发与校验。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import base64  # 引入 base64：提供本模块所需的基础能力
import hashlib  # 引入 hashlib：提供本模块所需的基础能力
import hmac  # 引入 hmac：提供本模块所需的基础能力
import os  # 引入 os：提供本模块所需的基础能力
import uuid  # 引入 uuid：提供本模块所需的基础能力
from datetime import datetime, timedelta, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

import jwt  # 引入 jwt：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.errors import UnauthorizedError  # 引入 app.core.errors：提供本模块所需的基础能力

_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）


# ---------------- 密码哈希 ----------------

def hash_password(password: str, iterations: int | None = None) -> str: # 调用 hash_password：执行对应业务步骤
    """返回 pbkdf2_sha256$iterations$salt_b64$hash_b64。"""
    iters = iterations or _settings.password_hash_iterations # 设定 iters：保存当前步骤处理结果
    salt = os.urandom(16) # 调用 urandom：执行对应业务步骤
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters) # 调用 encode：执行对应业务步骤
    return "pbkdf2_sha256${}${}${}".format( # 调用 format：按模板格式化文本
        iters,  # 处理iters,
        base64.b64encode(salt).decode("ascii"), # 调用 decode：执行对应业务步骤
        base64.b64encode(digest).decode("ascii"), # 调用 decode：执行对应业务步骤
    )


def verify_password(password: str, encoded: str) -> bool: # 调用 verify_password：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        algo, iters, salt_b64, hash_b64 = encoded.split("$", 3) # 调用 split：执行对应业务步骤
        if algo != "pbkdf2_sha256":  # 条件判定：algo != "pbkdf2_sha256":，命中后进入对应处理分支
            return False # 返回当前计算或渲染结果
        digest = hashlib.pbkdf2_hmac( # 调用 pbkdf2_hmac：执行对应业务步骤
            "sha256", password.encode("utf-8"), base64.b64decode(salt_b64), int(iters) # 调用 int：转换为整数
        )
        return hmac.compare_digest(digest, base64.b64decode(hash_b64)) # 调用 b64decode：执行对应业务步骤
    except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return False # 返回当前计算或渲染结果


# ---------------- JWT ----------------

def _now() -> datetime: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc) # 调用 now：执行对应业务步骤


def create_access_token( # 调用 create_access_token：执行对应业务步骤
    user_id: int, username: str, role: str, max_clearance: int,  # 处理最高密级权限、操作人标识、角色
    ttl_minutes: int | None = None, # 接口入参 ttl_minutes，由调用方按契约传入
) -> str: # 按业务契约完成当前步骤处理
    now = _now() # 调用 _now：执行对应业务步骤
    ttl = ttl_minutes or _settings.access_token_ttl_minutes # 设定 ttl：保存当前步骤处理结果
    payload = {  # 设定 结构化载荷：结构化载荷
        "sub": str(user_id),  # 处理操作人标识
        "username": username, # 映射 username → username，用于筛选与中文展示
        "role": role,  # 处理角色
        "max_clearance": max_clearance,  # 处理最高密级权限
        "type": "access", # 映射 type → access，用于筛选与中文展示
        "iat": now, # 映射 iat → now，用于筛选与中文展示
        "exp": now + timedelta(minutes=ttl), # 映射 exp → now + timedelta(minutes=ttl)，用于筛选与中文展示
        "jti": uuid.uuid4().hex, # 映射 jti → uuid.uuid4().hex，用于筛选与中文展示
    }
    return jwt.encode(payload, _settings.jwt_secret, algorithm=_settings.jwt_algorithm)  # 返回结构化载荷，作为本步骤输出


def create_refresh_token(user_id: int) -> tuple[str, str]:  # 定义 create_refresh_token：操作人标识
    """返回 (token, token_hash)。服务端只存 hash，不存原文。"""
    now = _now() # 调用 _now：执行对应业务步骤
    payload = {  # 设定 结构化载荷：结构化载荷
        "sub": str(user_id),  # 处理操作人标识
        "type": "refresh", # 映射 type → refresh，用于筛选与中文展示
        "iat": now, # 映射 iat → now，用于筛选与中文展示
        "exp": now + timedelta(days=_settings.refresh_token_ttl_days), # 映射 exp → now + timedelta(days=_settings.refresh_token_ttl_days)，用于筛选与中文展示
        "jti": uuid.uuid4().hex, # 映射 jti → uuid.uuid4().hex，用于筛选与中文展示
    }
    token = jwt.encode(payload, _settings.jwt_secret, algorithm=_settings.jwt_algorithm)  # 设定 令牌：结构化载荷
    return token, hash_token(token)  # 返回令牌，作为本步骤输出


def hash_token(token: str) -> str:  # 定义 hash_token：令牌
    return hashlib.sha256(token.encode("utf-8")).hexdigest()  # 返回令牌，作为本步骤输出


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:  # 定义 decode_token：令牌
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        payload = jwt.decode(  # 设定 结构化载荷：结构化载荷
            token, _settings.jwt_secret, algorithms=[_settings.jwt_algorithm]  # 设定 令牌：令牌
        )
    except jwt.ExpiredSignatureError as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        raise UnauthorizedError("令牌已过期") from exc  # 抛出异常：UnauthorizedError("令牌已过期") from exc，中止当前流程并向上层传播
    except jwt.InvalidTokenError as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        raise UnauthorizedError("令牌无效") from exc  # 抛出异常：UnauthorizedError("令牌无效") from exc，中止当前流程并向上层传播
    if payload.get("type") != expected_type:  # 条件判定：结构化载荷，命中后进入对应处理分支
        raise UnauthorizedError("令牌类型错误")  # 抛出异常：UnauthorizedError("令牌类型错误")，中止当前流程并向上层传播
    return payload  # 返回结构化载荷，作为本步骤输出

"""认证领域服务：登录、令牌刷新、用户创建。

编排：user_repo（数据）+ security（密码/JWT）+ audit_service（审计）。
不依赖 HTTP 请求/响应对象。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core import security  # 引入 app.core：提供本模块所需的基础能力
from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service  # 引入 app.domain.services：审计服务
from app.infrastructure.repositories import user_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力


def authenticate(db: Session, username: str, password: str, ip: str | None = None) -> dict: # 调用 authenticate：执行对应业务步骤
    """校验账号密码，签发访问/刷新令牌。"""
    user = user_repo.get_by_username(db, username) # 调用 get_by_username：执行对应业务步骤
    # 用户不存在也走一次哈希校验，降低用户名枚举侧信道
    stored_hash = user["password_hash"] if user else security.hash_password("dummy")
    if not user or not security.verify_password(password, stored_hash):  # 条件判定：not user or not security.verify_password(pass，命中后进入对应处理分支
        audit_service.record(  # 记录审计：审计服务
            db, user["id"] if user else None, username, "login_failed", # 按业务契约完成当前步骤处理
            "auth", ip=ip, clearance=user["max_clearance"] if user else None,  # 设定 "auth", ip：最高密级权限、密级权限
        )
        db.commit()  # 提交事务，使本次变更与审计记录原子落库
        raise UnauthorizedError("用户名或密码错误")  # 抛出异常：UnauthorizedError("用户名或密码错误")，中止当前流程并向上层传播
    if not user["active"]:  # 条件判定：not user["active"]:，命中后进入对应处理分支
        raise ForbiddenError("账号已停用")  # 抛出异常：ForbiddenError("账号已停用")，中止当前流程并向上层传播

    access = security.create_access_token( # 调用 create_access_token：执行对应业务步骤
        user["id"], user["username"], user["role"], user["max_clearance"]  # 处理最高密级权限、角色
    )
    refresh, refresh_hash = security.create_refresh_token(user["id"]) # 调用 create_refresh_token：执行对应业务步骤
    # 刷新令牌只存哈希
    db.execute(
        text(  # 处理text(
            "INSERT INTO refresh_token(user_id, token_hash, created_at, expires_at) "  # 处理创建时间、操作人标识
            "VALUES (:uid,:th,datetime('now'),datetime('now','+7 days'))" # 调用 datetime：执行对应业务步骤
        ),
        {"uid": user["id"], "th": refresh_hash}, # 按业务契约完成当前步骤处理
    )
    audit_service.record(  # 记录审计：审计服务
        db, user["id"], user["username"], "login", "auth", # 按业务契约完成当前步骤处理
        resource_id=str(user["id"]), clearance=user["max_clearance"], ip=ip,  # 设定 resource_id：最高密级权限、密级权限
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return { # 返回当前计算或渲染结果
        "access_token": access, # 映射 access_token → access，用于筛选与中文展示
        "refresh_token": refresh, # 映射 refresh_token → refresh，用于筛选与中文展示
        "token_type": "Bearer", # 映射 token_type → Bearer，用于筛选与中文展示
        "expires_in": security._settings.access_token_ttl_minutes * 60, # 映射 expires_in → security._settings.access_token_ttl_minutes * 60，用于筛选与中文展示
        "user": { # 映射 user → {，用于筛选与中文展示
            "id": user["id"], # 映射 id → user["id"]，用于筛选与中文展示
            "username": user["username"], # 映射 username → user["username"]，用于筛选与中文展示
            "display_name": user["display_name"], # 映射 display_name → user["display_name"]，用于筛选与中文展示
            "role": user["role"],  # 处理角色
            "max_clearance": user["max_clearance"],  # 处理最高密级权限
        },
    }


def create_user( # 调用 create_user：执行对应业务步骤
    db: Session, # 字段 db，定义数据结构契约
    username: str, # 字段 username，定义数据结构契约
    display_name: str, # 字段 display_name，定义数据结构契约
    password: str, # 字段 password，定义数据结构契约
    role: str,  # 处理角色
    max_clearance: int,  # 处理最高密级权限
    actor_id: int | None, # 字段 actor_id，定义数据结构契约
    actor_name: str, # 字段 actor_name，定义数据结构契约
) -> dict: # 按业务契约完成当前步骤处理
    """创建用户（仅管理员调用，守卫在 API 层）。"""
    if user_repo.get_by_username(db, username):  # 条件判定：user_repo.get_by_username(db, username):，命中后进入对应处理分支
        raise ConflictError("用户名已存在")  # 抛出异常：ConflictError("用户名已存在")，中止当前流程并向上层传播
    if role not in {"analyst", "engineer", "admin"}:  # 条件判定：角色，命中后进入对应处理分支
        from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise BadRequestError("角色非法")  # 抛出异常：BadRequestError("角色非法")，中止当前流程并向上层传播
    if not 0 <= max_clearance <= 3:  # 条件判定：最高密级权限，命中后进入对应处理分支
        from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise BadRequestError("密级必须在 0~3")  # 抛出异常：BadRequestError("密级必须在 0~3")，中止当前流程并向上层传播
    user = user_repo.create( # 调用 create：创建资源或任务
        db, username, display_name, security.hash_password(password), role, max_clearance  # 处理最高密级权限、角色
    )
    audit_service.record(  # 记录审计：审计服务
        db, actor_id, actor_name, "user_create", "users", # 按业务契约完成当前步骤处理
        resource_id=str(user["id"]), after={"username": username, "role": role,  # 设定 resource_id：角色
        "max_clearance": max_clearance}, clearance=max_clearance,  # 设定 最高密级权限、密级权限：最高密级权限
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return user # 返回当前计算或渲染结果

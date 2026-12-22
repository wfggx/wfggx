"""认证端点：登录、刷新、当前用户、用户管理。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Request  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.clearance import CLEARANCE_LABELS  # 引入 app.domain.clearance：提供本模块所需的基础能力
from app.domain.services import auth_service  # 引入 app.domain.services：提供本模块所需的基础能力
from app.schemas.auth import CreateUserRequest, LoginRequest, RefreshRequest  # 引入 app.schemas.auth：提供本模块所需的基础能力

router = APIRouter(prefix="/auth", tags=["auth"])  # 设定 路由：API 路由


@router.post("/login")  # 声明装饰器 @router.post：路由
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):  # 定义 login：结构化载荷、HTTP 请求封装、依赖注入
    ip = request.client.host if request.client else None  # 设定 ip：HTTP 请求封装、客户端
    data = auth_service.authenticate( # 调用 authenticate：执行对应业务步骤
        db, payload.username, payload.password, ip  # 处理结构化载荷
    )
    data["user"]["clearanceLabel"] = CLEARANCE_LABELS.get(data["user"]["max_clearance"], "") # 传入或设定 对应字段：最高密级权限
    return ok(data) # 调用 ok：执行对应业务步骤


@router.post("/refresh")  # 声明装饰器 @router.post：路由
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):  # 定义 refresh：结构化载荷、依赖注入
    from app.core import security  # 引入 app.core：提供本模块所需的基础能力
    from app.core.errors import UnauthorizedError  # 引入 app.core.errors：提供本模块所需的基础能力

    claims = security.decode_token(payload.refresh_token, expected_type="refresh")  # 设定 claims：结构化载荷
    uid = int(claims["sub"]) # 调用 int：转换为整数
    row = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT token_hash, revoked_at FROM refresh_token WHERE user_id=:u "  # 设定 操作人标识：操作人标识
            "ORDER BY id DESC LIMIT 1" # 按业务契约完成当前步骤处理
        ),
        {"u": uid}, # 按业务契约完成当前步骤处理
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not row or row["revoked_at"] or row["token_hash"] != security.hash_token(payload.refresh_token):  # 条件判定：结构化载荷，命中后进入对应处理分支
        raise UnauthorizedError("刷新令牌无效")  # 抛出异常：UnauthorizedError("刷新令牌无效")，中止当前流程并向上层传播
    user = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM users WHERE id=:id AND active=1"), # 调用 text：执行对应业务步骤
        {"id": uid}, # 按业务契约完成当前步骤处理
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not user:  # 条件判定：not user:，命中后进入对应处理分支
        raise UnauthorizedError("用户不可用")  # 抛出异常：UnauthorizedError("用户不可用")，中止当前流程并向上层传播
    access = security.create_access_token( # 调用 create_access_token：执行对应业务步骤
        user["id"], user["username"], user["role"], user["max_clearance"]  # 处理最高密级权限、角色
    )
    return ok({"accessToken": access, "tokenType": "Bearer"}) # 调用 ok：执行对应业务步骤


@router.get("/me")  # 声明装饰器 @router.get：路由
def me(user: CurrentUser = Depends(get_current_user)):  # 定义 me：依赖注入
    return ok({ # 调用 ok：执行对应业务步骤
        "id": user.id, # 映射 id → user.id，用于筛选与中文展示
        "username": user.username, # 映射 username → user.username，用于筛选与中文展示
        "role": user.role,  # 处理角色
        "maxClearance": user.max_clearance,  # 处理最高密级权限
        "clearanceLabel": CLEARANCE_LABELS.get(user.max_clearance, ""),  # 处理最高密级权限
    })


@router.post("/users")  # 声明装饰器 @router.post：路由
def create_user( # 调用 create_user：执行对应业务步骤
    payload: CreateUserRequest,  # 处理结构化载荷
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    actor: CurrentUser = Depends(require_role_at_least("admin")),  # 设定 操作主体：依赖注入
):
    user = auth_service.create_user( # 调用 create_user：执行对应业务步骤
        db, payload.username, payload.display_name, payload.password,  # 处理结构化载荷
        payload.role, payload.max_clearance, actor.id, actor.username,  # 处理最高密级权限、结构化载荷、操作主体、角色
    )
    return ok({"id": user["id"], "username": user["username"]}) # 调用 ok：执行对应业务步骤

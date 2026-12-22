"""依赖注入：当前用户解析、角色守卫、密级守卫。

所有受保护端点经 current_user 解析 JWT；写操作叠加 require_role/require_clearance。
密级不足统一抛 ForbiddenError（不暴露资源是否存在）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from dataclasses import dataclass  # 引入 dataclasses：提供本模块所需的基础能力
from typing import Callable  # 引入 typing：提供本模块所需的基础能力

from fastapi import Depends, Header, Request  # 引入 fastapi：依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.errors import ForbiddenError, UnauthorizedError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.core.logging import log_event, get_logger  # 引入 app.core.logging：提供本模块所需的基础能力
from app.core.security import decode_token  # 引入 app.core.security：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.clearance import role_at_least  # 引入 app.domain.clearance：提供本模块所需的基础能力

logger = get_logger(__name__) # 初始化模块日志器，用于运行留痕与故障追踪
_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）


@dataclass(frozen=True)  # 声明装饰器 @dataclass：冻结不可编辑
class CurrentUser:  # 定义类 CurrentUser：承载领域数据结构与行为
    id: int  # 处理id: int
    username: str # 字段 username，定义数据结构契约
    role: str  # 处理角色
    max_clearance: int  # 处理最高密级权限


def get_current_user( # 调用 get_current_user：执行对应业务步骤
    authorization: str | None = Header(default=None), # 接口入参 authorization，由调用方按契约传入
) -> CurrentUser: # 按业务契约完成当前步骤处理
    """从 Bearer Token 解析当前用户。"""
    if not authorization or not authorization.lower().startswith("bearer "):  # 条件判定：not authorization or not authorization.lower(，命中后进入对应处理分支
        raise UnauthorizedError("缺少认证令牌")  # 抛出异常：UnauthorizedError("缺少认证令牌")，中止当前流程并向上层传播
    token = authorization.split(" ", 1)[1].strip()  # 设定 令牌：令牌
    payload = decode_token(token, expected_type="access")  # 设定 结构化载荷：令牌
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return CurrentUser( # 调用 CurrentUser：执行对应业务步骤
            id=int(payload["sub"]),  # 设定 id：结构化载荷
            username=payload["username"],  # 设定 username：结构化载荷
            role=payload["role"],  # 设定 角色：结构化载荷、角色
            max_clearance=int(payload["max_clearance"]),  # 设定 最高密级权限：最高密级权限、结构化载荷
        )
    except (KeyError, ValueError) as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        raise UnauthorizedError("令牌声明无效") from exc  # 抛出异常：UnauthorizedError("令牌声明无效") from exc，中止当前流程并向上层传播


def require_role(*roles: str) -> Callable[..., CurrentUser]: # 调用 require_role：执行对应业务步骤
    """角色守卫工厂：当前用户角色须在允许集合中。"""
    def _guard(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:  # 定义 _guard：依赖注入
        if user.role not in roles:  # 条件判定：角色，命中后进入对应处理分支
            raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
        return user # 返回当前计算或渲染结果
    return _guard # 返回当前计算或渲染结果


def require_role_at_least(required: str) -> Callable[..., CurrentUser]: # 调用 require_role_at_least：执行对应业务步骤
    """角色层级守卫：analyst < engineer < admin。"""
    def _guard(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:  # 定义 _guard：依赖注入
        if not role_at_least(user.role, required):  # 条件判定：角色，命中后进入对应处理分支
            raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
        return user # 返回当前计算或渲染结果
    return _guard # 返回当前计算或渲染结果


def enforce_clearance(user: CurrentUser, object_clearance: int, action: str, resource_id: str) -> None:  # 定义 enforce_clearance：动作要素
    """密级守卫：越权抛 403 并写审计。"""
    if object_clearance > user.max_clearance:  # 条件判定：最高密级权限，命中后进入对应处理分支
        log_event(logger, 20, "越权尝试", # 调用 log_event：执行对应业务步骤
                  username=user.username, action=action,  # 设定 username：动作要素
                  resource_id=resource_id, object_clearance=object_clearance, # 设定 resource_id：保存当前步骤处理结果
                  max_clearance=user.max_clearance)  # 接收最高密级权限入参，供本步骤按该维度处理
        raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播

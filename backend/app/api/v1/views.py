"""视角/视图端点（M4）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel  # 引入 pydantic：请求/响应模型
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import view_service  # 引入 app.domain.services：提供本模块所需的基础能力

router = APIRouter(tags=["view"])  # 设定 路由：API 路由、视图


class BlueprintBody(BaseModel):  # 定义类 BlueprintBody：请求/响应模型
    blueprint: dict # 字段 blueprint，定义数据结构契约
    status: str = "draft"  # 设定 状态：草稿


@router.get("/viewpoints")  # 声明装饰器 @router.get：路由
def list_viewpoints( # 调用 list_viewpoints：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    return ok(view_service.viewpoints(db)) # 调用 viewpoints：执行对应业务步骤


@router.get("/views")  # 声明装饰器 @router.get：路由
def list_views( # 调用 list_views：执行对应业务步骤
    viewpointId: int | None = None, coverage: str | None = None, # 接口入参 viewpointId，由调用方按契约传入
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    return ok(view_service.views(db, viewpointId, coverage)) # 调用 views：执行对应业务步骤


@router.get("/views/{view_code}/rows")  # 声明装饰器 @router.get：DoDAF 视图码、路由
def get_view_rows( # 调用 get_view_rows：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    return ok(view_service.view_rows(db, view_code, user.max_clearance))  # 返回最高密级权限、DoDAF 视图码，作为本步骤输出


@router.get("/views/{view_code}/blueprint")  # 声明装饰器 @router.get：DoDAF 视图码、路由
def get_blueprint( # 调用 get_blueprint：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    return ok(view_service.get_blueprint(db, view_code))  # 返回DoDAF 视图码，作为本步骤输出


@router.put("/views/{view_code}/blueprint")  # 声明装饰器 @router.put：DoDAF 视图码、路由
def put_blueprint( # 调用 put_blueprint：执行对应业务步骤
    view_code: str, body: BlueprintBody,  # 处理DoDAF 视图码、请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    result = view_service.put_blueprint(db, view_code, body.blueprint, body.status)  # 设定 结果：DoDAF 视图码、状态、请求体
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(result)  # 返回结果，作为本步骤输出

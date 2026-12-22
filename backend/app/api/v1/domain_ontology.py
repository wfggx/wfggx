"""任务领域本体 API：构建、任务树、任务详情与候选覆盖核对。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel, Field  # 引入 pydantic：请求/响应模型、字段约束
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import domain_ontology_service as svc  # 引入 app.domain.services：领域本体服务

router = APIRouter(prefix="/domain-ontology", tags=["domain-ontology"])  # 设定 路由：API 路由、领域来源


class CheckBody(BaseModel):  # 定义类 CheckBody：请求/响应模型
    model_config = {"populate_by_name": True} # 设定 model_config：保存当前步骤处理结果
    taskCode: str | None = Field(default=None, alias="taskCode") # 接口入参 taskCode，由调用方按契约传入
    semanticRoles: list[str] = Field(default_factory=list, alias="semanticRoles") # 接口入参 semanticRoles，由调用方按契约传入


@router.get("/stats")  # 声明装饰器 @router.get：路由
def stats(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):  # 定义 stats：依赖注入
    return ok(svc.stats(db)) # 调用 stats：执行对应业务步骤


@router.post("/rebuild")  # 声明装饰器 @router.post：路由
def rebuild(db: Session = Depends(get_db),  # 定义 rebuild：依赖注入
            user: CurrentUser = Depends(require_role_at_least("engineer"))): # 接口入参 user，由调用方按契约传入
    return ok(svc.rebuild(db, user_id=user.id, user_name=user.username))  # 返回操作人名称、操作人标识，作为本步骤输出


@router.get("/tasks")  # 声明装饰器 @router.get：路由
def list_tasks( # 调用 list_tasks：执行对应业务步骤
    search: str | None = None, # 接口入参 search，由调用方按契约传入
    level: int | None = None, # 接口入参 level，由调用方按契约传入
    parentCode: str | None = None, # 接口入参 parentCode，由调用方按契约传入
    page: int = 1, limit: int = 50,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.list_tasks(db, search=search, level=level, # 调用 list_tasks：执行对应业务步骤
                             parent_code=parentCode, page=page, limit=min(max(1, limit), 200)))  # 设定 parent_code：分页上限、页码


@router.get("/tasks/{code}")  # 声明装饰器 @router.get：路由、编码
def task_detail(code: str, db: Session = Depends(get_db),  # 定义 task_detail：依赖注入、编码
                user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    return ok(svc.task_detail(db, code))  # 返回编码，作为本步骤输出


@router.post("/check")  # 声明装饰器 @router.post：路由
def check(body: CheckBody, db: Session = Depends(get_db),  # 定义 check：依赖注入、请求体
          user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    return ok(svc.check_candidate(db, task_code=body.taskCode, semantic_roles=body.semanticRoles))  # 返回ART 任务码、请求体，作为本步骤输出

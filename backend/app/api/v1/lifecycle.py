"""生命周期与发布端点（段8）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel  # 引入 pydantic：请求/响应模型
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import lifecycle_service  # 引入 app.domain.services：生命周期服务
from app.infrastructure.repositories import lifecycle_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.schemas.review import LifecycleData, LifecycleUpsert  # 引入 app.schemas.review：提供本模块所需的基础能力

router = APIRouter(prefix="/lifecycle", tags=["lifecycle"])  # 设定 路由：API 路由


class PublishBody(BaseModel):  # 定义类 PublishBody：请求/响应模型
    targetType: str # 字段 targetType，定义数据结构契约
    targetId: int # 字段 targetId，定义数据结构契约
    note: str | None = None # 接口入参 note，由调用方按契约传入


def _ldto(r: dict) -> dict: # 调用 _ldto：执行对应业务步骤
    return LifecycleData( # 调用 LifecycleData：执行对应业务步骤
        targetType=r["target_type"], targetId=r["target_id"],  # 设定 targetType：关系终点
        knowledgeStatus=r["knowledge_status"], relationType=r.get("relation_type"), # 调用 get：按键读取字段值
        relatedId=r.get("related_id"), effectiveFrom=r.get("effective_from"), # 调用 get：按键读取字段值
        effectiveTo=r.get("effective_to"), publishedAt=r.get("published_at"), # 调用 get：按键读取字段值
        metaJson=r.get("meta_json") or "{}", # 调用 get：按键读取字段值
    ).model_dump(by_alias=True) # 调用 model_dump：执行对应业务步骤


@router.put("")  # 声明装饰器 @router.put：路由
def upsert_lifecycle( # 调用 upsert_lifecycle：执行对应业务步骤
    body: LifecycleUpsert,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    row = lifecycle_service.upsert(  # 设定 row：生命周期服务
        db, target_type=body.targetType, target_id=body.targetId,  # 设定 db, target_type：关系终点、请求体
        status=body.knowledgeStatus, relation_type=body.relationType,  # 设定 状态：请求体
        related_id=body.relatedId, effective_from=body.effectiveFrom,  # 设定 related_id：请求体
        effective_to=body.effectiveTo, user_id=user.id, user_name=user.username,  # 设定 effective_to：操作人名称、操作人标识、请求体
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(_ldto(row)) # 调用 _ldto：执行对应业务步骤


@router.get("")  # 声明装饰器 @router.get：路由
def get_lifecycle( # 调用 get_lifecycle：执行对应业务步骤
    targetType: str = Query(...), targetId: int = Query(...), # 接口入参 targetType，由调用方按契约传入
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    row = lifecycle_repo.get(db, targetType, targetId) # 调用 get：按键读取字段值
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("生命周期记录不存在")  # 抛出异常：NotFoundError("生命周期记录不存在")，中止当前流程并向上层传播
    return ok(_ldto(row)) # 调用 _ldto：执行对应业务步骤


@router.post("/publish")  # 声明装饰器 @router.post：路由
def publish( # 调用 publish：执行对应业务步骤
    body: PublishBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    row = lifecycle_service.publish(  # 设定 row：生命周期服务
        db, target_type=body.targetType, target_id=body.targetId,  # 设定 db, target_type：关系终点、请求体
        publisher_clearance=user.max_clearance, user_id=user.id, # 传入或设定 对应字段：最高密级权限、操作人标识
        user_name=user.username, note=body.note,  # 设定 操作人名称：请求体
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(_ldto(row)) # 调用 _ldto：执行对应业务步骤

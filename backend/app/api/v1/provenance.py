"""统一数据来源（provenance）接口。

任一知识对象（实例/本体/术语）的多维来源，单一入口，前端复用渲染。
"""
from fastapi import APIRouter, Depends  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import provenance_service  # 引入 app.domain.services：九维来源服务

router = APIRouter(prefix="/provenance", tags=["provenance"])  # 设定 路由：九维来源契约、API 路由


@router.get("/instances/{target_id}")  # 声明装饰器 @router.get：关系终点、路由
def instance_sources(target_id: int, db: Session = Depends(get_db),  # 定义 instance_sources：关系终点、依赖注入
                     user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    return ok(provenance_service.instance_sources(db, target_id, user.max_clearance))  # 返回九维来源服务、最高密级权限、关系终点，作为本步骤输出


@router.get("/ontology/{target_id}")  # 声明装饰器 @router.get：关系终点、路由
def ontology_sources(target_id: int, db: Session = Depends(get_db),  # 定义 ontology_sources：关系终点、依赖注入
                     user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    return ok(provenance_service.ontology_sources(db, target_id, user.max_clearance))  # 返回九维来源服务、最高密级权限、关系终点，作为本步骤输出


@router.get("/terms/{target_id}")  # 声明装饰器 @router.get：关系终点、路由
def term_sources(target_id: int, db: Session = Depends(get_db),  # 定义 term_sources：关系终点、依赖注入
                 user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    return ok(provenance_service.term_sources(db, target_id, user.max_clearance))  # 返回九维来源服务、最高密级权限、关系终点，作为本步骤输出

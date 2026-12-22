"""本体图谱结构 API：基础本体（L0）与领域本体（L1）真实结构查看。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import dm2_foundation_service, ontology_graph_service as svc  # 引入 app.domain.services：DM2 基础本体服务、本体图谱结构服务

router = APIRouter(prefix="/ontology-graph", tags=["ontology-graph"])  # 设定 路由：API 路由、图谱


@router.get("/foundation")  # 声明装饰器 @router.get：路由
def foundation( # 调用 foundation：执行对应业务步骤
    relationCode: str | None = None,  # 设定 关系码：关系码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.foundation_graph(db, relation_code=relationCode))  # 返回L0 基础本体图谱、关系码，作为本步骤输出


@router.get("/foundation/verify")  # 声明装饰器 @router.get：路由
def verify(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):  # 定义 verify：依赖注入
    return ok(dm2_foundation_service.verify(db))  # 返回DM2 基础本体服务，作为本步骤输出


@router.get("/facets")  # 声明装饰器 @router.get：路由
def facets(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):  # 定义 facets：依赖注入
    return ok(svc.facets(db)) # 调用 facets：执行对应业务步骤


@router.get("/domain")  # 声明装饰器 @router.get：路由、领域来源
def domain(  # 定义 domain：领域来源
    elementType: str | None = None,  # 设定 本体要素类型：本体要素类型
    dataGroup: str | None = None,  # 设定 DM2 数据组：DM2 数据组
    domain: str | None = None,  # 设定 领域来源：领域来源
    layer: str | None = None,  # 设定 本体层级：本体层级
    relationCode: str | None = None,  # 设定 关系码：关系码
    search: str | None = None, # 接口入参 search，由调用方按契约传入
    limit: int = Query(180, ge=1, le=800),  # 设定 分页上限：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.domain_graph(  # 返回L1 领域本体图谱，作为本步骤输出
        db, element_types=elementType, data_groups=dataGroup, domains=domain, # 传入或设定 对应字段：本体要素类型、DM2 数据组、领域来源集合、领域来源
        layers=layer, relation_code=relationCode, search=search, limit=limit,  # 设定 layers：关系码、分页上限、本体层级
    ))

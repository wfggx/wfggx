"""裁剪包端点（M6）：预览 / 生成 / 列表 / 导出。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import subset_service  # 引入 app.domain.services：提供本模块所需的基础能力
from app.schemas.subset import SubsetCreate, SubsetFilter  # 引入 app.schemas.subset：提供本模块所需的基础能力

router = APIRouter(prefix="/subsets", tags=["subset"])  # 设定 路由：API 路由、视图子集


@router.post("/preview")  # 声明装饰器 @router.post：路由
def preview_subset(body: SubsetFilter,  # 定义 preview_subset：请求体
                   db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
                   _: CurrentUser = Depends(require_role_at_least("analyst"))):  # 设定 _: CurrentUser：依赖注入
    return ok(subset_service.preview(db, body.model_dump()))  # 返回请求体，作为本步骤输出


@router.post("")  # 声明装饰器 @router.post：路由
def create_subset(body: SubsetCreate,  # 定义 create_subset：请求体
                  db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
                  user: CurrentUser = Depends(require_role_at_least("engineer"))): # 接口入参 user，由调用方按契约传入
    data = body.model_dump()  # 设定 data：请求体
    result = subset_service.create(  # 设定 结果：结果
        db, name=data.get("name") or "未命名裁剪包",  # 接收名称入参，供本步骤按该维度处理
        owner_id=user.id, user_name=user.username,  # 设定 owner_id：操作人名称
        filters=data, publish=bool(data.get("publish", False)), # 调用 get：按键读取字段值
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(result)  # 返回结果，作为本步骤输出


@router.get("")  # 声明装饰器 @router.get：路由
def list_subsets(db: Session = Depends(get_db),  # 定义 list_subsets：依赖注入
                 user: CurrentUser = Depends(require_role_at_least("analyst"))): # 接口入参 user，由调用方按契约传入
    items = subset_service_export_list(db, user.max_clearance)  # 设定 数据条目：最高密级权限
    # 统一为分页信封，与前端 Paged<Subset> 契约一致
    return ok({"items": items, "total": len(items)})


def subset_service_export_list(db: Session, max_clearance: int) -> list[dict]:  # 定义 subset_service_export_list：最高密级权限
    from app.infrastructure.repositories import subset_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
    return subset_repo.list_all(db, max_clearance)  # 返回最高密级权限，作为本步骤输出


@router.get("/{subset_id}/export")  # 声明装饰器 @router.get：路由、导出
def export_subset(subset_id: int, # 调用 export_subset：执行对应业务步骤
                  maxClearance: int = Query(..., ge=0, le=3), # 接口入参 maxClearance，由调用方按契约传入
                  db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
                  user: CurrentUser = Depends(require_role_at_least("analyst"))): # 接口入参 user，由调用方按契约传入
    manifest = subset_service.export(  # 设定 manifest：导出
        db, subset_id, recipient_clearance=maxClearance, # 传入或设定 对应字段：按业务契约赋值
        user_id=user.id, user_name=user.username, creator_clearance=user.max_clearance,  # 设定 操作人标识：最高密级权限、操作人名称
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(manifest) # 调用 ok：执行对应业务步骤

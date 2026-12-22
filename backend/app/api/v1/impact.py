"""影响分析端点（M6）：闭包 + 视图投影影响面。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import impact_service  # 引入 app.domain.services：提供本模块所需的基础能力
from app.schemas.subset import ImpactRequest  # 引入 app.schemas.subset：提供本模块所需的基础能力

router = APIRouter(prefix="/impact", tags=["impact"])  # 设定 路由：API 路由、影响分析


@router.post("/analyze")  # 声明装饰器 @router.post：路由
def analyze_impact(body: ImpactRequest,  # 定义 analyze_impact：请求体
                   db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
                   user: CurrentUser = Depends(require_role_at_least("analyst"))): # 接口入参 user，由调用方按契约传入
    result = impact_service.analyze(  # 设定 结果：结果
        db, target_type=body.targetType, target_id=body.targetId, depth=body.depth,  # 设定 db, target_type：关系终点、请求体
        max_clearance=user.max_clearance, created_by=user.id,  # 接收最高密级权限入参，供本步骤按该维度处理
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(result)  # 返回结果，作为本步骤输出

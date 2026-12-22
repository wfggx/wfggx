"""验收端点（M8）：八段进度与上线门禁 Go/No-Go。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import acceptance_service  # 引入 app.domain.services：提供本模块所需的基础能力

router = APIRouter(prefix="/acceptance", tags=["acceptance"])  # 设定 路由：上线验收、API 路由


@router.get("/report")  # 声明装饰器 @router.get：路由
def acceptance_report(db: Session = Depends(get_db),  # 定义 acceptance_report：依赖注入
                      _: CurrentUser = Depends(require_role_at_least("engineer"))):  # 设定 _: CurrentUser：依赖注入
    return ok(acceptance_service.report(db)) # 调用 report：执行对应业务步骤


@router.get("/stages")  # 声明装饰器 @router.get：路由
def stage_progress(db: Session = Depends(get_db),  # 定义 stage_progress：依赖注入
                   _: CurrentUser = Depends(require_role_at_least("analyst"))):  # 设定 _: CurrentUser：依赖注入
    return ok(acceptance_service.eight_stages(db)) # 调用 eight_stages：执行对应业务步骤

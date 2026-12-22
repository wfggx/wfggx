"""系统端点：健康检查、就绪检查、统计快照。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from fastapi import APIRouter, Depends  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.db.migrate import applied_versions  # 引入 app.db.migrate：提供本模块所需的基础能力

router = APIRouter(tags=["system"])  # 设定 路由：API 路由
_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）


@router.get("/health")  # 声明装饰器 @router.get：路由
def health(db: Session = Depends(get_db)):  # 定义 health：依赖注入
    """存活 + DB/LLM 通道/数据规模状态。"""
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        db_status = "ok" if db.execute(text("SELECT 1")).scalar_one() == 1 else "error" # 调用 scalar_one：执行对应业务步骤
    except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        db_status = "error" # 设定 db_status：保存当前步骤处理结果
    counts: dict[str, int] = {} # 接口入参 counts，由调用方按契约传入
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        for table in ("users", "document", "instance", "audit_log"):  # 遍历处理：审计日志表、浏览器文档对象、知识实例，逐项执行下方逻辑
            counts[table] = db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one() # 调用 scalar_one：执行对应业务步骤
    except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        pass  # 处理pass
    # AI 通道与熔断状态（继承：health 反映当前通道）
    try:
        from app.domain.services.extraction_service import llm_status  # 引入 app.domain.services.extraction_service：提供本模块所需的基础能力
        ai = llm_status() # 调用 llm_status：执行对应业务步骤
    except Exception:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        ai = {"channel": _settings.llm_mode, "breakers": {}} # 设定 ai：保存当前步骤处理结果
    return ok({ # 调用 ok：执行对应业务步骤
        "status": "healthy" if db_status == "ok" else "degraded",  # 设定 状态：降级通道
        "db": db_status, # 映射 db → db_status，用于筛选与中文展示
        "llm_channel": _settings.llm_mode, # 映射 llm_channel → _settings.llm_mode，用于筛选与中文展示
        "ai": ai, # 映射 ai → ai，用于筛选与中文展示
        "data_scale": counts, # 映射 data_scale → counts，用于筛选与中文展示
        "ts": datetime.now(timezone.utc).isoformat(), # 映射 ts → datetime.now(timezone.utc).isoformat()，用于筛选与中文展示
    })


@router.get("/ready")  # 声明装饰器 @router.get：路由
def ready(db: Session = Depends(get_db)):  # 定义 ready：依赖注入
    """就绪：迁移是否全部应用。"""
    applied = applied_versions(db.get_bind()) # 调用 get_bind：执行对应业务步骤
    return ok({"ready": bool(applied), "applied_migrations": sorted(applied)}) # 调用 sorted：执行对应业务步骤


@router.get("/me/stats")  # 声明装饰器 @router.get：路由
def my_stats(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):  # 定义 my_stats：依赖注入
    """当前用户可见范围内统计（密级过滤，防侧信道）。"""
    visible_docs = db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM document WHERE deleted_at IS NULL AND classification <= :mc"),  # 设定 密级、软删除时间：密级、软删除时间
        {"mc": user.max_clearance},  # 处理最高密级权限
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    pending_review = db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM review_queue WHERE status='pending' AND classification <= :mc"),  # 设定 状态：密级
        {"mc": user.max_clearance},  # 处理最高密级权限
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    return ok({"visible_documents": visible_docs, "pending_review": pending_review}) # 调用 ok：执行对应业务步骤

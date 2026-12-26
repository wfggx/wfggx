"""运维端点（M7）：审计查询 / 指标树 / 备份管理。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import ops_service  # 引入 app.domain.services：提供本模块所需的基础能力
from app.infrastructure.repositories import ops_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

router = APIRouter(prefix="/ops", tags=["ops"])  # 设定 路由：API 路由、运行指标


@router.get("/audit")  # 声明装饰器 @router.get：路由、审计
def audit_log(  # 定义 audit_log：审计日志表
    page: int = Query(1, ge=1), limit: int = Query(50, ge=1, le=200),  # 设定 页码：分页上限
    actor: str | None = None, action: str | None = None,  # 设定 操作主体：动作要素
    resourceType: str | None = None, # 接口入参 resourceType，由调用方按契约传入
    dateFrom: str | None = None, dateTo: str | None = None, # 接口入参 dateFrom，由调用方按契约传入
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """审计查询：admin 可见全部；其它角色受自身密级过滤。"""
    effective_mc = 3 if user.role == "admin" else user.max_clearance  # 设定 effective_mc：最高密级权限、角色
    return ok(ops_service.audit_query( # 调用 audit_query：执行对应业务步骤
        db, max_clearance=effective_mc, page=page, limit=limit,  # 设定 最高密级权限：分页上限、页码
        actor=actor, action=action, resource_type=resourceType,  # 设定 操作主体：动作要素、操作主体
        date_from=dateFrom, date_to=dateTo, # 设定 date_from：保存当前步骤处理结果
    ))


@router.get("/metrics")  # 声明装饰器 @router.get：运行指标、路由
def metrics(db: Session = Depends(get_db),  # 定义 metrics：运行指标、依赖注入
            user: CurrentUser = Depends(require_role_at_least("analyst"))): # 接口入参 user，由调用方按契约传入
    return ok(ops_service.metrics(db, user.max_clearance))  # 返回最高密级权限、运行指标，作为本步骤输出


@router.post("/metrics/snapshot")  # 声明装饰器 @router.post：运行指标、路由
def snapshot(db: Session = Depends(get_db),  # 定义 snapshot：依赖注入
             user: CurrentUser = Depends(require_role_at_least("engineer"))): # 接口入参 user，由调用方按契约传入
    result = ops_service.snapshot(db, "global", user.max_clearance)  # 设定 结果：最高密级权限
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(result)  # 返回结果，作为本步骤输出


@router.get("/metrics/snapshots")  # 声明装饰器 @router.get：运行指标、路由
def snapshots(scope: str | None = None, limit: int = 20,  # 定义 snapshots：分页上限
              db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
              _: CurrentUser = Depends(require_role_at_least("analyst"))):  # 设定 _: CurrentUser：依赖注入
    items = ops_repo.list_snapshots(db, scope, limit)  # 设定 数据条目：分页上限
    return ok({"items": items, "total": len(items)})  # 返回数据条目、总条数，作为本步骤输出


@router.post("/instance-relations/rebuild")  # 声明装饰器 @router.post：重建真实实例关系
def rebuild_instance_relations(db: Session = Depends(get_db),  # 依赖注入
                               _: CurrentUser = Depends(require_role_at_least("engineer"))):  # 工程师及以上
    """按真实证据与 DM2 本体边重建实例关系，返回构建统计。"""
    from app.domain.services import instance_relation_service  # 局部导入避免启动循环
    return ok(instance_relation_service.rebuild(db))  # 返回关系构建统计


@router.get("/knowledge-health")  # M42：知识模型健康诊断（维度/锚点/证据/视图/规定级链路）
def knowledge_health(db: Session = Depends(get_db),  # 注入数据库会话
                     _: CurrentUser = Depends(require_role_at_least("analyst"))):  # 分析角色及以上
    """返回真实知识模型诊断指标，供持续核验维度与语义网合理性。"""
    from app.domain.services import knowledge_health_service  # 局部导入避免循环
    return ok(knowledge_health_service.diagnose(db))  # 返回诊断结果


@router.post("/knowledge-model/rebuild")  # M42：按真实证据一键重算知识模型
def rebuild_knowledge_model(db: Session = Depends(get_db),  # 注入数据库会话
                            _: CurrentUser = Depends(require_role_at_least("engineer"))):  # 工程师及以上
    """重选实例主类、重建证据门控关系、重算视图归属与规定条目间关系。"""
    from app.domain.services import (  # 局部导入避免循环
        doctrine_statement_service, instance_anchor_service,
        instance_relation_service, view_coverage_service,
    )
    anchors = instance_anchor_service.reanchor(db)  # 主类锚点治理
    relations = instance_relation_service.rebuild(db)  # 证据门控关系
    views = view_coverage_service.rebuild_views(db)  # 视图语义重算
    stmt_rels = doctrine_statement_service.build_statement_relations(db)  # 规定条目间关系
    db.commit()  # 原子提交
    return ok({"anchors": anchors, "relations": relations,  # 返回真实统计
               "viewLinks": views["totalLinks"], "statementRelations": stmt_rels})  # 视图与规定关系


@router.post("/backup")  # 声明装饰器 @router.post：路由、备份
def backup_now(db: Session = Depends(get_db),  # 定义 backup_now：依赖注入
               _: CurrentUser = Depends(require_role_at_least("admin"))):  # 设定 _: CurrentUser：依赖注入
    return ok(ops_service.backup(db))  # 返回备份，作为本步骤输出


@router.get("/backups")  # 声明装饰器 @router.get：路由
def backups(db: Session = Depends(get_db),  # 定义 backups：依赖注入
            _: CurrentUser = Depends(require_role_at_least("engineer"))):  # 设定 _: CurrentUser：依赖注入
    items = ops_service.list_backups()  # 设定 数据条目：数据条目
    return ok({"items": items, "total": len(items)})  # 返回数据条目、总条数，作为本步骤输出

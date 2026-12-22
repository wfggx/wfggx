"""实例与四维归属端点（M4）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel  # 引入 pydantic：请求/响应模型
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import instance_service, instance_dedup_service  # 引入 app.domain.services：提供本模块所需的基础能力

router = APIRouter(prefix="/instances", tags=["instance"])  # 设定 路由：API 路由、知识实例


class InstancePatch(BaseModel):  # 定义类 InstancePatch：请求/响应模型
    nodeLinks: list[int] | None = None # 接口入参 nodeLinks，由调用方按契约传入
    views: list[str] | None = None # 接口入参 views，由调用方按契约传入
    domains: list[str] | None = None  # 设定 领域来源集合：领域来源集合
    tasks: list[str] | None = None # 接口入参 tasks，由调用方按契约传入
    classification: int | None = None  # 设定 密级：密级
    label: str | None = None  # 设定 中文字段标签映射：中文字段标签映射
    labelEn: str | None = None  # 设定 英文标签：英文标签


class DedupDecision(BaseModel):  # 定义类 DedupDecision：请求/响应模型
    decision: str # 字段 decision，定义数据结构契约


@router.get("/duplicates")  # 声明装饰器 @router.get：路由
def list_duplicates( # 调用 list_duplicates：执行对应业务步骤
    status: str | None = None, page: int = 1, limit: int = 50,  # 设定 状态：分页上限、页码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    return ok(instance_dedup_service.list_candidates(db, status=status, page=page, limit=limit))  # 返回状态、分页上限、页码，作为本步骤输出


@router.post("/duplicates/scan")  # 声明装饰器 @router.post：路由
def scan_duplicates( # 调用 scan_duplicates：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(instance_dedup_service.scan(db, max_clearance=user.max_clearance, user_id=user.id))  # 返回最高密级权限、操作人标识，作为本步骤输出


@router.post("/duplicates/{candidate_id}/decide")  # 声明装饰器 @router.post：路由
def decide_duplicate( # 调用 decide_duplicate：执行对应业务步骤
    candidate_id: int, body: DedupDecision,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(instance_dedup_service.decide(db, candidate_id, decision=body.decision,  # 返回请求体，作为本步骤输出
                                            user_id=user.id, user_name=user.username))  # 设定 操作人标识：操作人名称


@router.get("")  # 声明装饰器 @router.get：路由
def search_instances( # 调用 search_instances：执行对应业务步骤
    viewCode: str | None = None, nodeId: int | None = None, # 接口入参 viewCode，由调用方按契约传入
    domainGroup: str | None = None, taskCode: str | None = None, # 接口入参 domainGroup，由调用方按契约传入
    q: str | None = None, reviewStatus: str | None = None,  # 设定 q: str | None：复核状态
    lifecycleState: str | None = None, # 接口入参 lifecycleState，由调用方按契约传入
    documentId: int | None = None, versionId: int | None = None,  # 设定 文档标识：版本标识
    page: int = 1, limit: int = 50,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    result = instance_service.search(  # 设定 结果：结果
        db, max_clearance=user.max_clearance, view_code=viewCode, node_id=nodeId,  # 设定 最高密级权限：最高密级权限、DoDAF 视图码
        domain_group=domainGroup, task_code=taskCode, q=q,  # 设定 domain_group：ART 任务码
        review_status=reviewStatus, lifecycle_state=lifecycleState,  # 接收复核状态入参，供本步骤按该维度处理
        document_id=documentId, version_id=versionId,  # 设定 文档归属：版本归属、文档标识、版本标识
        page=page, limit=limit,  # 设定 页码：分页上限、页码
    )
    return ok(result)  # 返回结果，作为本步骤输出


@router.get("/{instance_id}")  # 声明装饰器 @router.get：路由
def get_instance( # 调用 get_instance：执行对应业务步骤
    instance_id: int, # 字段 instance_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    return ok(instance_service.detail(db, instance_id, user.max_clearance))  # 返回最高密级权限，作为本步骤输出


@router.patch("/{instance_id}")  # 声明装饰器 @router.patch：路由
def patch_instance( # 调用 patch_instance：执行对应业务步骤
    instance_id: int, body: InstancePatch,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    result = instance_service.patch_dimensions(  # 设定 结果：结果
        db, instance_id, user_id=user.id, user_name=user.username,  # 设定 操作人标识：操作人名称
        max_clearance=user.max_clearance, node_links=body.nodeLinks,  # 设定 最高密级权限：最高密级权限、请求体
        views=body.views, domains=body.domains, tasks=body.tasks,  # 设定 views：领域来源集合、请求体
        classification=body.classification, label=body.label, label_en=body.labelEn,  # 设定 密级：密级、英文标签、中文字段标签映射
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(result)  # 返回结果，作为本步骤输出


@router.get("/{instance_id}/evidence")  # 声明装饰器 @router.get：证据锚点、路由
def get_evidence( # 调用 get_evidence：执行对应业务步骤
    instance_id: int, # 字段 instance_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    from app.core.errors import ForbiddenError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
    from app.infrastructure.repositories import instance_repo  # 引入 app.infrastructure.repositories：知识实例仓储
    inst = instance_repo.get_instance(db, instance_id)  # 设定 inst：知识实例仓储
    if not inst:  # 条件判定：not inst:，命中后进入对应处理分支
        raise NotFoundError("实例不存在")  # 抛出异常：NotFoundError("实例不存在")，中止当前流程并向上层传播
    if inst["classification"] > user.max_clearance:  # 条件判定：密级、最高密级权限，命中后进入对应处理分支
        raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
    rows = instance_repo.evidence_chain(db, instance_id)  # 设定 rows：知识实例仓储
    items = [{  # 设定 数据条目：数据条目
        "id": r["id"], "paragraphId": r["paragraph_id"], "quote": r["quote"], # 映射 id → r["id"], "paragraphId": r["paragraph_id"], "quote": r["quote"]，用于筛选与中文展示
        "pageNo": r["page_no"], "charStart": r["char_start"], "charEnd": r["char_end"],  # 处理字符起始偏移、字符结束偏移
        "sourceHash": r.get("source_hash"), # 映射 sourceHash → r.get("source_hash")，用于筛选与中文展示
    } for r in rows] # 按业务契约完成当前步骤处理
    # 统一为分页信封，与前端 Paged 契约及站内其余列表端点一致
    return ok({"items": items, "total": len(items)})

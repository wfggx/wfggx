"""要素抽取端点：创建任务、查状态、候选列表、闸门统计。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Header, Query  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import extraction_service  # 引入 app.domain.services：通用要素抽取服务
from app.infrastructure.repositories import extraction_repo  # 引入 app.infrastructure.repositories：抽取仓储
from app.schemas.capabilities import ToInstancesBody  # 引入 app.schemas.capabilities：提供本模块所需的基础能力
from app.schemas.extraction import ExtractionJobData, ExtractionJobRequest, ResultItem, ResultPage  # 引入 app.schemas.extraction：提供本模块所需的基础能力

router = APIRouter(prefix="/extraction", tags=["extraction"])  # 设定 路由：要素抽取、API 路由


def _job_dto(row: dict) -> dict: # 调用 _job_dto：执行对应业务步骤
    params = json.loads(row.get("params_json") or "{}")  # 设定 请求参数：请求参数
    return ExtractionJobData( # 调用 ExtractionJobData：执行对应业务步骤
        id=row["id"], documentId=row["document_id"], versionId=row["version_id"],  # 设定 id：文档归属、版本归属、文档标识
        status=row["status"], channelUsed=row.get("channel_used"),  # 接收状态入参，供本步骤按该维度处理
        degradedFrom=json.loads(row.get("degraded_from_json") or "[]"), # 装配数据行字段，映射数据库列到接口契约
        progress=json.loads(row.get("progress_json") or "{}"), # 装配数据行字段，映射数据库列到接口契约
        error=json.loads(row["error_json"]) if row.get("error_json") else None, # 装配数据行字段，映射数据库列到接口契约
        ontologyScope=({**(params.get("ontologyScope") or {}),  # 设定 领域本体抽取范围：领域本体抽取范围、请求参数
                        "basis": params.get("basis", "domain_ontology"),  # 处理请求参数
                        "anchorCount": params.get("anchorCount", 0)}  # 处理请求参数
                       if params.get("basis") == "domain_ontology" else params.get("ontologyScope")),  # 条件判定：领域本体抽取范围、请求参数，命中后进入对应处理分支
    ).model_dump(by_alias=True) # 调用 model_dump：执行对应业务步骤


@router.post("/jobs", status_code=202)  # 声明装饰器 @router.post：路由
def create_job( # 调用 create_job：执行对应业务步骤
    body: ExtractionJobRequest,  # 处理请求体
    idempotency_key: str = Header(..., alias="Idempotency-Key"),  # 设定 幂等键：别名
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    job = extraction_service.create_job(  # 设定 job：通用要素抽取服务
        db, document_id=body.document_id, version_id=body.version_id,  # 设定 文档归属：文档归属、版本归属、请求体
        idempotency_key=idempotency_key, user_id=user.id, user_name=user.username,  # 设定 幂等键：幂等键、操作人名称、操作人标识
        ontology_scope=body.ontology_scope,  # 设定 ontology_scope：请求体
    )
    return ok(_job_dto(job)) # 调用 _job_dto：执行对应业务步骤


@router.post("/jobs/{job_id}/to-instances")  # 声明装饰器 @router.post：路由
def results_to_instances( # 调用 results_to_instances：执行对应业务步骤
    job_id: int, # 字段 job_id，定义数据结构契约
    body: ToInstancesBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """把依据领域本体抽取的合规候选提升为知识实例（带证据、归属与生命周期）。"""
    return ok(extraction_service.save_extraction_results_to_instances(  # 返回通用要素抽取服务，作为本步骤输出
        db, job_id=job_id, result_ids=body.result_ids, all_results=body.all,  # 设定 db, job_id：请求体
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,  # 设定 操作人标识：最高密级权限、操作人名称
    ))


@router.get("/jobs/{job_id}")  # 声明装饰器 @router.get：路由
def get_job( # 调用 get_job：执行对应业务步骤
    job_id: int, # 字段 job_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    job = extraction_repo.get_job(db, job_id)  # 设定 job：抽取仓储
    if not job:  # 条件判定：not job:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("任务不存在")  # 抛出异常：NotFoundError("任务不存在")，中止当前流程并向上层传播
    return ok(_job_dto(job)) # 调用 _job_dto：执行对应业务步骤


@router.get("/jobs/{job_id}/results")  # 声明装饰器 @router.get：路由
def list_results( # 调用 list_results：执行对应业务步骤
    job_id: int, # 字段 job_id，定义数据结构契约
    conforms: int | None = Query(default=None, ge=0, le=1),  # 设定 七要素合规校验：七要素合规校验
    review_status: str | None = None,  # 设定 复核状态：复核状态
    page: int = 1,  # 设定 页码：页码
    limit: int = 50,  # 设定 分页上限：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    job = extraction_repo.get_job(db, job_id)  # 设定 job：抽取仓储
    if not job:  # 条件判定：not job:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("任务不存在")  # 抛出异常：NotFoundError("任务不存在")，中止当前流程并向上层传播
    rows, total = extraction_repo.list_results(  # 设定 总条数：抽取仓储
        db, job_id, conforms, review_status, limit, max(0, (page - 1) * limit)  # 执行调用：复核状态、七要素合规校验、分页上限、页码
    )
    conforms_count = db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM extraction_result WHERE job_id=:j AND conforms=1"),  # 设定 抽取候选结果表：七要素合规校验
        {"j": job_id}, # 按业务契约完成当前步骤处理
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    items = []  # 设定 数据条目：数据条目
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        payload = json.loads(r.get("payload_json") or "{}")  # 设定 结构化载荷：结构化载荷
        items.append(ResultItem(  # 处理数据条目
            id=r["id"], paraId=r.get("para_id"), pageNo=r.get("page_no"), # 调用 get：按键读取字段值
            sourceChannel=r["source_channel"], provider=r.get("provider"),  # 设定 sourceChannel：抽取通道
            confidence=r.get("confidence"), conforms=bool(r["conforms"]),  # 设定 置信度：置信度、七要素合规校验
            violations=json.loads(r.get("violations_json") or "[]"),  # 设定 校核违规项：校核违规项
            reviewStatus=r["review_status"], payload=payload,  # 设定 复核状态：复核状态、结构化载荷
            evidence=payload.get("evidence"),  # 设定 证据锚点：证据锚点、结构化载荷
        ).model_dump(by_alias=True)) # 调用 model_dump：执行对应业务步骤
    dto = ResultPage(items=items, total=total, page=page, limit=limit, conformsCount=conforms_count)  # 设定 dto：合规候选数、数据条目、总条数
    return ok(dto.model_dump(by_alias=True)) # 调用 model_dump：执行对应业务步骤

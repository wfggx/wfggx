"""术语对齐端点（段4）：分析、列表、裁决。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Header, Query, Request  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel  # 引入 pydantic：请求/响应模型
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.errors import BadRequestError, ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.clearance import CLEARANCE_LABELS  # 引入 app.domain.clearance：提供本模块所需的基础能力
from app.domain.services import alignment_service  # 引入 app.domain.services：术语对齐服务
from app.infrastructure.repositories import alignment_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.schemas.alignment import AlignmentItem, AlignmentPage  # 引入 app.schemas.alignment：提供本模块所需的基础能力

router = APIRouter(prefix="/documents", tags=["alignment"])  # 设定 路由：术语对齐、API 路由
decision_router = APIRouter(prefix="/term-alignment", tags=["alignment"])  # 设定 decision_router：术语对齐、API 路由、运行术语库
_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）


class DecisionBody(BaseModel):  # 定义类 DecisionBody：请求/响应模型
    decision: str # 字段 decision，定义数据结构契约
    note: str | None = None # 接口入参 note，由调用方按契约传入


def _align_dto(row: dict) -> dict: # 调用 _align_dto：执行对应业务步骤
    return AlignmentItem( # 调用 AlignmentItem：执行对应业务步骤
        id=row["id"], paraId=row.get("para_id"), pageNo=row.get("page_no"), # 装配数据行字段，映射数据库列到接口契约
        surface=row["surface"], matchType=row["match_type"], # 装配数据行字段，映射数据库列到接口契约
        targetTermId=row.get("target_term_id"), targetCanonical=row.get("target_canonical"), # 装配数据行字段，映射数据库列到接口契约
        targetDefinition=row.get("target_definition"), targetLabelEn=row.get("target_label_en"), # 装配数据行字段，映射数据库列到接口契约
        confidence=row.get("confidence"),  # 接收置信度入参，供本步骤按该维度处理
        needsReview=bool((row.get("confidence") or 0) < _settings.confidence_threshold),  # 设定 needsReview：置信度
        decision=row["decision"], # 装配数据行字段，映射数据库列到接口契约
    ).model_dump(by_alias=True) # 调用 model_dump：执行对应业务步骤


@router.post("/{document_id}/term-alignment/analyze")  # 声明装饰器 @router.post：文档归属、术语对齐、路由、运行术语库
def analyze_alignment( # 调用 analyze_alignment：执行对应业务步骤
    document_id: int,  # 处理文档归属
    request: Request,  # 处理HTTP 请求封装
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),  # 设定 幂等键：别名
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    ip = request.client.host if request.client else None  # 设定 ip：HTTP 请求封装、客户端
    result = alignment_service.analyze(  # 设定 结果：术语对齐服务
        db, document_id=document_id, idempotency_key=idempotency_key,  # 设定 文档归属：幂等键、文档归属
        user_id=user.id, user_name=user.username,  # 设定 操作人标识：操作人名称
    )
    return ok(result)  # 返回结果，作为本步骤输出


@router.get("/{document_id}/term-alignment")  # 声明装饰器 @router.get：文档归属、术语对齐、路由、运行术语库
def list_alignment( # 调用 list_alignment：执行对应业务步骤
    document_id: int,  # 处理文档归属
    decision: str | None = None, # 接口入参 decision，由调用方按契约传入
    match_type: str | None = None, # 接口入参 match_type，由调用方按契约传入
    page: int = 1,  # 设定 页码：页码
    limit: int = 50,  # 设定 分页上限：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    ver = alignment_repo.get_latest_confirmed_version(db, document_id)  # 设定 ver：文档归属
    version_id = ver["id"] if ver else -1  # 设定 版本归属：版本归属
    rows, total = alignment_repo.list_candidates(  # 设定 总条数：总条数
        db, version_id, decision, match_type, limit, max(0, (page - 1) * limit)  # 执行调用：版本归属、分页上限、页码
    )
    dto = AlignmentPage( # 调用 AlignmentPage：执行对应业务步骤
        items=[_align_dto(r) for r in rows], total=total, page=page, limit=limit  # 设定 数据条目：总条数、分页上限、页码
    )
    return ok(dto.model_dump(by_alias=True)) # 调用 model_dump：执行对应业务步骤


@decision_router.post("/{candidate_id}/decision") # 调用 post：执行对应业务步骤
def decide_alignment( # 调用 decide_alignment：执行对应业务步骤
    candidate_id: int, # 字段 candidate_id，定义数据结构契约
    body: DecisionBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    # 兼容前端历史取值 accepted；领域服务统一使用 approved/rejected
    decision = {"accepted": "approved", "approved": "approved",
                "rejected": "rejected"}.get(body.decision)  # 执行调用：请求体
    if not decision:  # 条件判定：not decision:，命中后进入对应处理分支
        raise BadRequestError("decision 只能是 accepted/approved/rejected")  # 抛出异常：BadRequestError("decision 只能是 accepted/approved/re，中止当前流程并向上层传播
    updated = alignment_service.decide(  # 设定 updated：术语对齐服务
        db, candidate_id=candidate_id, decision=decision, note=body.note, # 传入或设定 对应字段：请求体
        user_id=user.id, user_name=user.username,  # 设定 操作人标识：操作人名称
    )
    return ok(_align_dto(updated)) # 调用 _align_dto：执行对应业务步骤

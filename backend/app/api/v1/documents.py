"""文档端点：导入、列表、详情、画像、解析（灌数段 1-3）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力

from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Form, Header, Request, UploadFile  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel  # 引入 pydantic：请求/响应模型
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import NotFoundError, ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.clearance import CLEARANCE_LABELS  # 引入 app.domain.clearance：提供本模块所需的基础能力
from app.domain.services import (audit_service, document_service, document_relation_service,  # 引入 app.domain.services：领域服务
                                 ingest_pipeline_service)  # 导入即全链路自动加工编排
from app.infrastructure.repositories import document_repo  # 引入 app.infrastructure.repositories：文档仓储
from app.schemas.document import DocumentData, ImportResult, ParseResult, ProfileUpsert  # 引入 app.schemas.document：提供本模块所需的基础能力

router = APIRouter(prefix="/documents", tags=["document"])  # 设定 路由：API 路由、浏览器文档对象


class RelationBody(BaseModel):  # 定义类 RelationBody：请求/响应模型
    targetId: int # 字段 targetId，定义数据结构契约
    relationType: str # 字段 relationType，定义数据结构契约
    note: str | None = None # 接口入参 note，由调用方按契约传入


class ProfileExtractBody(BaseModel):  # 存量文档重抽画像请求体
    confirm: bool = True  # 达到置信度阈值时是否自动确认画像


def _source_fmt(row: dict) -> str: # 调用 _source_fmt：执行对应业务步骤
    """从原始文件路径推断真实格式（docx/xlsx 抽取后以 txt 形态落库）。"""
    sp = row.get("source_path") # 装配数据行字段，映射数据库列到接口契约
    if sp:  # 条件判定：sp:，命中后进入对应处理分支
        ext = Path(sp).suffix.lower().lstrip(".") # 调用 lstrip：执行对应业务步骤
        if ext in {"docx", "xlsx", "pdf", "txt"}:  # 条件判定：ext in {"docx", "xlsx", "pdf", "txt"}:，命中后进入对应处理分支
            return ext # 返回当前计算或渲染结果
    return row["fmt"] # 返回当前计算或渲染结果


def _doc_dto(row: dict) -> dict: # 调用 _doc_dto：执行对应业务步骤
    return DocumentData( # 调用 DocumentData：执行对应业务步骤
        id=row["id"], title=row["title"], docNo=row.get("doc_no"),  # 设定 id：标题
        classification=row["classification"],  # 接收密级入参，供本步骤按该维度处理
        classificationLabel=CLEARANCE_LABELS.get(row["classification"], ""), # 传入或设定 对应字段：密级
        fmt=_source_fmt(row), pageCount=row.get("page_count"), # 装配数据行字段，映射数据库列到接口契约
        versionId=row.get("version_id"), profileStatus=row.get("profile_status"),  # 设定 版本标识与画像状态
        translationCount=row.get("translation_count", 0),  # 设定 版本标识：版本归属
        createdAt=row["created_at"],  # 设定 createdAt：创建时间
    ).model_dump(by_alias=True) # 调用 model_dump：执行对应业务步骤


def _profile_dto(row: dict) -> dict: # 调用 _profile_dto：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "versionId": row["version_id"],  # 处理版本归属、版本标识
        "docNo": row.get("doc_no"), "revisionNo": row.get("revision_no"),  # 处理版本号
        "issuingOrg": row.get("issuing_org"), "effectiveFrom": row.get("effective_from"), # 映射 issuingOrg → row.get("issuing_org"), "effectiveFrom": row.get("effective_from")，用于筛选与中文展示
        "effectiveTo": row.get("effective_to"), # 映射 effectiveTo → row.get("effective_to")，用于筛选与中文展示
        "domainTags": json.loads(row.get("domain_tags_json") or "[]"), # 映射 domainTags → json.loads(row.get("domain_tags_json") or "[]")，用于筛选与中文展示
        "businessTypes": json.loads(row.get("business_types_json") or "[]"), # 映射 businessTypes → json.loads(row.get("business_types_json") or "[]")，用于筛选与中文展示
        "levelTags": json.loads(row.get("level_tags_json") or "[]"), # 映射 levelTags → json.loads(row.get("level_tags_json") or "[]")，用于筛选与中文展示
        "classification": row["classification"],  # 处理密级
        "profileStatus": row["profile_status"], # 映射 profileStatus → row["profile_status"]，用于筛选与中文展示
        "meta": json.loads(row.get("meta_json") or "{}"), # 映射 meta → json.loads(row.get("meta_json") or "{}")，用于筛选与中文展示
    }


@router.post("")  # 声明装饰器 @router.post：路由
async def import_document( # 调用 import_document：执行对应业务步骤
    request: Request,  # 处理HTTP 请求封装
    file: UploadFile, # 字段 file，定义数据结构契约
    classification: int = Form(...),  # 设定 密级：密级
    title: str | None = Form(default=None),  # 设定 标题：标题
    auto_confirm_profile: bool = Form(default=True),  # 上传后是否自动确认达标画像
    auto_pipeline: bool = Form(default=True),  # 上传后是否自动执行全链路加工（默认开启）
    translate_first: bool = Form(default=False),  # 是否先用真实模型译成中文再对齐抽取
    translate_limit: int = Form(default=200),  # 译文先行段落上限
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),  # 设定 幂等键：别名
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    content = await file.read() # 调用 read：执行对应业务步骤
    ip = request.client.host if request.client else None  # 设定 ip：HTTP 请求封装、客户端
    result = document_service.import_document(  # 设定 结果：结果
        db, filename=file.filename or "upload.txt", content=content, title=title,  # 设定 db, filename：标题
        classification=classification, idempotency_key=idempotency_key,  # 设定 密级：幂等键、密级
        user_id=user.id, user_name=user.username, ip=ip,  # 设定 操作人标识：操作人名称
        auto_confirm_profile=auto_confirm_profile,  # 画像自动确认策略
    )
    # 上传即全链路：解析、术语对齐、要素抽取、实例形成与关系重建由系统自动完成
    if auto_pipeline and not result.get("idempotent"):  # 仅对新导入文档自动加工
        result["pipeline"] = ingest_pipeline_service.run_for_document(  # 执行全链路编排
            db, document_id=result["document_id"], version_id=result["version_id"],  # 文档与版本
            user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,  # 操作人与权限
            translate_first=translate_first, translate_limit=translate_limit,  # 译文先行策略
        )  # 写入加工结果
    return ok(ImportResult(**result).model_dump(by_alias=True))  # 返回结果，作为本步骤输出


@router.get("")  # 声明装饰器 @router.get：路由
def list_documents( # 调用 list_documents：执行对应业务步骤
    page: int = 1, limit: int = 20, q: str | None = None,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    limit = min(max(limit, 1), 100)  # 接收分页上限入参，供本步骤按该维度处理
    rows, total = document_repo.list_documents(  # 设定 总条数：文档仓储
        db, user.max_clearance, limit, (page - 1) * limit, q=(q or "").strip() or None  # 设定 最高密级权限、分页上限：最高密级权限、分页上限
    )
    return ok({"items": [_doc_dto(r) for r in rows], "total": total, "page": page, "limit": limit})  # 返回数据条目、总条数、分页上限，作为本步骤输出


@router.get("/{document_id}")  # 声明装饰器 @router.get：文档归属、路由
def get_document( # 调用 get_document：执行对应业务步骤
    document_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    row = document_repo.get_document(db, document_id, user.max_clearance)  # 设定 row：最高密级权限、文档仓储、文档归属
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    return ok(_doc_dto(row)) # 调用 _doc_dto：执行对应业务步骤


@router.get("/{document_id}/relations")  # 声明装饰器 @router.get：文档归属、路由
def list_document_relations( # 调用 list_document_relations：执行对应业务步骤
    document_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    return ok(document_relation_service.list_relations( # 调用 list_relations：执行对应业务步骤
        db, document_id=document_id, max_clearance=user.max_clearance))  # 设定 文档归属：最高密级权限、文档归属


@router.post("/{document_id}/relations")  # 声明装饰器 @router.post：文档归属、路由
def add_document_relation( # 调用 add_document_relation：执行对应业务步骤
    document_id: int, body: RelationBody,  # 处理文档归属、请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(document_relation_service.add_relation( # 调用 add_relation：执行对应业务步骤
        db, source_id=document_id, target_id=body.targetId, relation_type=body.relationType,  # 设定 关系起点：文档归属、关系终点、请求体
        note=body.note, user_id=user.id, user_name=user.username,  # 设定 note：操作人名称、操作人标识、请求体
        max_clearance=user.max_clearance))  # 接收最高密级权限入参，供本步骤按该维度处理


@router.delete("/{document_id}/relations/{relation_id}")  # 声明装饰器 @router.delete：文档归属、路由
def delete_document_relation( # 调用 delete_document_relation：执行对应业务步骤
    document_id: int, relation_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    document_relation_service.delete_relation( # 调用 delete_relation：执行对应业务步骤
        db, relation_id=relation_id, user_id=user.id, user_name=user.username,  # 设定 db, relation_id：操作人名称、操作人标识
        max_clearance=user.max_clearance)  # 接收最高密级权限入参，供本步骤按该维度处理
    return ok({"deleted": True}) # 调用 ok：执行对应业务步骤


@router.post("/{document_id}/delete-impact")  # 声明装饰器 @router.post：文档归属、路由、影响分析
def delete_impact( # 调用 delete_impact：执行对应业务步骤
    document_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """删除前影响评估：文档不存在时返回 404。"""
    doc = document_repo.get_document(db, document_id, user.max_clearance)  # 设定 doc：最高密级权限、文档仓储、文档归属
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    return ok({"title": doc["title"], **document_repo.count_impact(db, document_id)})  # 返回文档仓储、文档归属、标题，作为本步骤输出


@router.delete("/{document_id}")  # 声明装饰器 @router.delete：文档归属、路由
def delete_document( # 调用 delete_document：执行对应业务步骤
    document_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """软删文档：同步标删该版本下的实例与规定，保留版本/段落/证据原文供审计追溯。"""
    doc = document_repo.get_document(db, document_id, user.max_clearance)  # 设定 doc：最高密级权限、文档仓储、文档归属
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    impact = document_repo.count_impact(db, document_id)  # 设定 影响分析：文档仓储、文档归属
    if not document_repo.soft_delete(db, document_id):  # 条件判定：文档仓储、文档归属，命中后进入对应处理分支
        raise NotFoundError("文档不存在或已删除")  # 抛出异常：NotFoundError("文档不存在或已删除")，中止当前流程并向上层传播
    audit_service.record(  # 记录审计：审计服务
        db, user.id, user.username, "document_delete", "document",  # 处理浏览器文档对象
        resource_id=str(document_id), before={"title": doc["title"]},  # 设定 resource_id：文档归属、标题
        after={"deleted": True, "impact": impact}, clearance=doc["classification"],  # 设定 after：密级、密级权限、影响分析
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok({"id": document_id, "deleted": True, "impact": impact})  # 返回文档归属、影响分析，作为本步骤输出


@router.get("/{document_id}/profile")  # 声明装饰器 @router.get：文档归属、路由
def get_profile( # 调用 get_profile：执行对应业务步骤
    document_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    doc = document_repo.get_document(db, document_id, user.max_clearance)  # 设定 doc：最高密级权限、文档仓储、文档归属
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    ver = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),  # 设定 文档版本表、文档归属：文档版本表、文档归属
        {"d": document_id},  # 处理文档归属
    ).first() # 调用 first：执行对应业务步骤
    if not ver:  # 条件判定：not ver:，命中后进入对应处理分支
        raise NotFoundError("版本不存在")  # 抛出异常：NotFoundError("版本不存在")，中止当前流程并向上层传播
    row = document_repo.get_profile(db, ver[0])  # 设定 row：文档仓储
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return ok(None) # 调用 ok：执行对应业务步骤
    return ok(_profile_dto(row)) # 调用 _profile_dto：执行对应业务步骤


@router.put("/{document_id}/profile")  # 声明装饰器 @router.put：文档归属、路由
def upsert_profile( # 调用 upsert_profile：执行对应业务步骤
    document_id: int,  # 处理文档归属
    payload: ProfileUpsert,  # 处理结构化载荷
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    doc = document_repo.get_document(db, document_id, user.max_clearance)  # 设定 doc：最高密级权限、文档仓储、文档归属
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    ver = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),  # 设定 文档版本表、文档归属：文档版本表、文档归属
        {"d": document_id},  # 处理文档归属
    ).first() # 调用 first：执行对应业务步骤
    if not ver:  # 条件判定：not ver:，命中后进入对应处理分支
        raise NotFoundError("版本不存在")  # 抛出异常：NotFoundError("版本不存在")，中止当前流程并向上层传播
    data = { # 设定 data：保存当前步骤处理结果
        "doc_no": payload.doc_no, "revision_no": payload.revision_no,  # 处理版本号、结构化载荷
        "issuing_org": payload.issuing_org, "effective_from": payload.effective_from,  # 处理结构化载荷
        "effective_to": payload.effective_to, "domain_tags": payload.domain_tags,  # 处理结构化载荷
        "business_types": payload.business_types, "level_tags": payload.level_tags,  # 处理结构化载荷
        "classification": payload.classification,  # 处理密级、结构化载荷
    }
    row = document_service.upsert_profile( # 调用 upsert_profile：执行对应业务步骤
        db, version_id=ver[0], data=data, confirm=payload.confirm,  # 设定 版本归属：结构化载荷
        user_id=user.id, user_name=user.username,  # 设定 操作人标识：操作人名称
    )
    return ok(_profile_dto(row)) # 调用 _profile_dto：执行对应业务步骤


@router.post("/{document_id}/profile/extract")  # 存量文档重抽画像端点
def extract_profile(  # 从原文补抽画像并回填管理属性
    document_id: int,  # 处理文档归属
    body: ProfileExtractBody,  # 处理结构化载荷
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")),  # 接口入参 user，由调用方按契约传入
):
    """存量文档补抽画像：回填 document 属性与 doctrine_profile（含证据锚点）。"""
    return ok(document_service.extract_profile_for_document(  # 调用领域服务执行重抽
        db, document_id=document_id, confirm=body.confirm,  # 文档归属与确认策略
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,  # 操作人与密级权限
    ))


@router.post("/{document_id}/pipeline/run")  # 一键全链路加工端点
def run_ingest_pipeline(  # 对已导入文档补做或重做全链路加工
    document_id: int,  # 处理文档归属
    version_id: int | None = None,  # 可选指定版本，默认最新版本
    translate_first: bool = False,  # 是否先用真实翻译模型生成段落译文再加工
    translate_limit: int = 200,  # 译文先行时的段落上限，控制导入耗时
    db: Session = Depends(get_db),  # 依赖注入数据库会话
    user: CurrentUser = Depends(require_role_at_least("engineer")),  # 工程及以上角色
):
    """按系统真实链路完成画像、解析、对齐、抽取、实例与关系重建（幂等）。"""
    return ok(ingest_pipeline_service.run_for_document(  # 执行全链路编排
        db, document_id=document_id, version_id=version_id,  # 文档与版本
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,  # 操作人与权限
        translate_first=translate_first, translate_limit=translate_limit,  # 译文先行策略
    ))  # 返回结果


@router.post("/{document_id}/structure/parse")  # 声明装饰器 @router.post：文档归属、路由
def parse_structure( # 调用 parse_structure：执行对应业务步骤
    document_id: int,  # 处理文档归属
    version_id: int = Form(...),  # 设定 版本归属：版本归属
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),  # 设定 幂等键：别名
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    result = document_service.parse_structure(  # 设定 结果：结果
        db, document_id=document_id, version_id=version_id,  # 设定 文档归属：文档归属、版本归属
        idempotency_key=idempotency_key, user_id=user.id, user_name=user.username,  # 设定 幂等键：幂等键、操作人名称、操作人标识
    )
    return ok(ParseResult(**result).model_dump(by_alias=True))  # 返回结果，作为本步骤输出


@router.get("/{document_id}/paragraphs")  # 声明装饰器 @router.get：文档归属、路由
def list_paragraphs( # 调用 list_paragraphs：执行对应业务步骤
    document_id: int,  # 处理文档归属
    page: int = 1, limit: int = 50, page_no: int | None = None,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    doc = document_repo.get_document(db, document_id, user.max_clearance)  # 设定 doc：最高密级权限、文档仓储、文档归属
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        raise NotFoundError("文档不存在")  # 抛出异常：NotFoundError("文档不存在")，中止当前流程并向上层传播
    ver = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM document_version WHERE document_id=:d ORDER BY version_no DESC LIMIT 1"),  # 设定 文档版本表、文档归属：文档版本表、文档归属
        {"d": document_id},  # 处理文档归属
    ).first() # 调用 first：执行对应业务步骤
    rows, total = document_repo.list_paragraphs(  # 设定 总条数：文档仓储
        db, ver[0], page_no, limit, (page - 1) * limit  # 处理分页上限、页码
    )
    items = [  # 设定 数据条目：数据条目
        {"paraId": r["id"], "paraIndex": r["para_index"], "pageNo": r["page_no"], # 按业务契约完成当前步骤处理
         "text": r["text"], "charStart": r["char_start"], "charEnd": r["char_end"]}  # 处理字符起始偏移、字符结束偏移
        for r in rows  # 遍历处理：r in rows，逐项执行下方逻辑
    ]
    return ok({"items": items, "total": total, "page": page, "limit": limit})  # 返回数据条目、总条数、分页上限，作为本步骤输出

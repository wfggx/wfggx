"""M9 能力扩展端点：文档属性 / 译文 / 术语↔本体 / 术语抽取 / 语义网。

挂载在 documents prefix 下（属性/译文/术语对齐）与独立 prefix（术语/本体/语义网）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Header, Query  # 引入 fastapi：API 路由、依赖注入
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import capabilities_service as svc  # 引入 app.domain.services：能力服务
from app.domain.services import audit_service, projection_service, translation_service  # 引入 app.domain.services：审计服务
from app.domain.services import view_data_sync, view_edit_validation  # 引入 app.domain.services：实例数据校核闸门
from app.infrastructure.repositories import capabilities_repo as repo, view_edit_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.infrastructure.repositories import view_binding_repo as view_bindings  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.schemas.capabilities import (  # 引入 app.schemas.capabilities：提供本模块所需的基础能力
    AttributesPatch, BatchOntologyBody, NodeBindingBody, TermCreate, TermExtractionCreate, TermUpdate, # 按业务契约完成当前步骤处理
    ToInstancesBody, ToTermsBody, TranslationGenerate, TranslationUpdate, ViewEditsBody, # 按业务契约完成当前步骤处理
)

# ---------- 文档子资源（挂在 /documents 语义下，独立 router 聚合路径） ----------
doc_router = APIRouter(prefix="/documents", tags=["capabilities-doc"])


@doc_router.get("/{document_id}/attributes")  # 声明装饰器 @doc_router.get：文档归属
def get_attributes( # 调用 get_attributes：执行对应业务步骤
    document_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.get_attributes(db, document_id, user.max_clearance))  # 返回最高密级权限、文档归属，作为本步骤输出


@doc_router.patch("/{document_id}/attributes") # 处理文档归属
def patch_attributes( # 调用 patch_attributes：执行对应业务步骤
    document_id: int,  # 处理文档归属
    body: AttributesPatch,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    data = body.model_dump(by_alias=False, exclude_none=True)  # 设定 data：请求体
    return ok(svc.patch_attributes(db, document_id, data, user.id, user.username, user.max_clearance))  # 返回最高密级权限、文档归属，作为本步骤输出


@doc_router.get("/{document_id}/translations")  # 声明装饰器 @doc_router.get：文档归属
def list_translations( # 调用 list_translations：执行对应业务步骤
    document_id: int,  # 处理文档归属
    targetLang: str | None = None, # 接口入参 targetLang，由调用方按契约传入
    page: int = 1, limit: int = 50,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    limit = min(max(limit, 1), 200)  # 接收分页上限入参，供本步骤按该维度处理
    items, total = repo.list_translations(db, document_id, targetLang, limit, (page - 1) * limit,  # 设定 数据条目、总条数：文档归属、分页上限、页码
                                          user.max_clearance)  # 处理最高密级权限
    return ok({"items": items, "total": total, "page": page, "limit": limit})  # 返回数据条目、总条数、分页上限，作为本步骤输出


@doc_router.get("/{document_id}/translations/compare")  # 声明装饰器 @doc_router.get：文档归属
def compare_translation_segments( # 调用 compare_translation_segments：执行对应业务步骤
    document_id: int,  # 处理文档归属
    targetLang: str | None = None, # 接口入参 targetLang，由调用方按契约传入
    page: int = 1, limit: int = 50,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    """逐段对照：以原文段落为骨架，左右对齐译文（含未翻译段落）。"""
    limit = min(max(limit, 1), 200)  # 接收分页上限入参，供本步骤按该维度处理
    items, total = repo.compare_segments(  # 设定 数据条目、总条数：数据条目、总条数
        db, document_id, targetLang, limit, (page - 1) * limit, user.max_clearance)  # 执行调用：最高密级权限、文档归属、分页上限、页码
    return ok({"items": items, "total": total, "page": page, "limit": limit})  # 返回数据条目、总条数、分页上限，作为本步骤输出


@doc_router.post("/{document_id}/translations/generate") # 处理文档归属
def generate_translations( # 调用 generate_translations：执行对应业务步骤
    document_id: int,  # 处理文档归属
    body: TranslationGenerate,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(translation_service.generate( # 调用 generate：执行对应业务步骤
        db, document_id=document_id, version_id=body.version_id,  # 设定 文档归属：文档归属、版本归属、请求体
        target_lang=body.target_lang, method=body.method, limit=body.limit,  # 设定 target_lang：分页上限、请求体
        user_id=user.id, user_name=user.username,  # 设定 操作人标识：操作人名称
    ))


@doc_router.put("/{document_id}/translations/{translation_id}")  # 声明装饰器 @doc_router.put：文档归属
def update_translation( # 调用 update_translation：执行对应业务步骤
    document_id: int,  # 处理文档归属
    translation_id: int, # 字段 translation_id，定义数据结构契约
    body: TranslationUpdate,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    t = repo.get_translation(db, translation_id, user.max_clearance)  # 设定 t：最高密级权限
    if not t or t["documentId"] != document_id:  # 条件判定：文档归属、文档标识，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("译文不存在")  # 抛出异常：NotFoundError("译文不存在")，中止当前流程并向上层传播
    before = {"status": t.get("status"), "translatedText": t.get("translatedText")}  # 设定 before：状态
    updated = repo.update_translation(db, document_id, translation_id,  # 设定 updated：文档归属
                                      body.translated_text, body.status)  # 处理状态、请求体
    audit_service.record(db, user.id, user.username, "translation_update", "translation",  # 记录审计：审计服务、译文
                         resource_id=str(translation_id), before=before, # 调用 str：转换为字符串
                         after={"status": updated.get("status"),  # 设定 after：状态
                                "translatedText": (updated.get("translatedText") or "")[:200]}, # 映射 translatedText → (updated.get("translatedText") or "")[:200]}，用于筛选与中文展示
                         clearance=0)  # 设定 密级权限：密级权限
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(updated) # 调用 ok：执行对应业务步骤


# ---------- 抽取结果 → 术语 ----------
@doc_router.post("/{document_id}/translations/{translation_id}/approve")
def approve_translation( # 调用 approve_translation：执行对应业务步骤
    document_id: int, translation_id: int,  # 处理文档归属
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    t = repo.get_translation(db, translation_id, user.max_clearance)  # 设定 t：最高密级权限
    if not t or t["documentId"] != document_id:  # 条件判定：文档归属、文档标识，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("译文不存在")  # 抛出异常：NotFoundError("译文不存在")，中止当前流程并向上层传播
    before = {"status": t.get("status"), "translatedText": t.get("translatedText")}  # 设定 before：状态
    updated = repo.update_translation(db, document_id, translation_id,  # 设定 updated：文档归属
                                      t["translatedText"], "approved") # 按业务契约完成当前步骤处理
    audit_service.record(db, user.id, user.username, "translation_approve", "translation",  # 记录审计：审计服务、译文
                         resource_id=str(translation_id), before=before, # 调用 str：转换为字符串
                         after={"status": "approved", "translatedText": (t.get("translatedText") or "")[:200]},  # 设定 after：状态
                         clearance=0)  # 设定 密级权限：密级权限
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(updated) # 调用 ok：执行对应业务步骤


# 独立 prefix：术语 / 本体 / 语义网 / 投影
router = APIRouter(tags=["capabilities"])


@router.post("/extraction/jobs/{job_id}/to-terms")  # 声明装饰器 @router.post：要素抽取、路由
def extraction_to_terms( # 调用 extraction_to_terms：执行对应业务步骤
    job_id: int, # 字段 job_id，定义数据结构契约
    body: ToTermsBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.adopt_results_to_terms( # 调用 adopt_results_to_terms：执行对应业务步骤
        db, job_id, body.result_ids, body.all, user.id, user.username, user.max_clearance,  # 处理最高密级权限、请求体
    ))


@router.get("/terms")  # 声明装饰器 @router.get：路由
def list_terms( # 调用 list_terms：执行对应业务步骤
    search: str | None = None, language: str | None = None, # 接口入参 search，由调用方按契约传入
    workflowStatus: str | None = None, # 接口入参 workflowStatus，由调用方按契约传入
    page: int = 1, limit: int = 50,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    limit = min(max(limit, 1), 200)  # 接收分页上限入参，供本步骤按该维度处理
    return ok(svc.list_terms(db, search, language, limit, (page - 1) * limit,  # 返回分页上限、页码，作为本步骤输出
                             user.max_clearance, workflowStatus))  # 处理最高密级权限


@router.post("/terms", status_code=201)  # 声明装饰器 @router.post：路由
def create_term( # 调用 create_term：执行对应业务步骤
    body: TermCreate,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.create_term( # 调用 create_term：执行对应业务步骤
        db, canonical=body.canonical, language=body.language, definition=body.definition,  # 设定 db, canonical：权威定义、请求体
        domain=body.domain, classification=body.classification, alts=body.alts,  # 设定 领域来源：密级、领域来源、请求体
        user_id=user.id, user_name=user.username,  # 设定 操作人标识：操作人名称
    ))


@router.patch("/terms/{term_id}")  # 声明装饰器 @router.patch：路由
def update_term( # 调用 update_term：执行对应业务步骤
    term_id: int, # 字段 term_id，定义数据结构契约
    body: TermUpdate,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.update_term( # 调用 update_term：执行对应业务步骤
        db, term_id, canonical=body.canonical, label_en=body.label_en, # 传入或设定 对应字段：英文标签、请求体
        definition=body.definition, domain=body.domain,  # 设定 权威定义：权威定义、领域来源、请求体
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,  # 设定 操作人标识：最高密级权限、操作人名称
    ))


@router.post("/terms/{term_id}/confirm")  # 声明装饰器 @router.post：路由
def confirm_term( # 调用 confirm_term：执行对应业务步骤
    term_id: int, # 字段 term_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.confirm_term(db, term_id, user.id, user.username, user.max_clearance))  # 返回最高密级权限，作为本步骤输出


@router.post("/terms/{term_id}/to-ontology")  # 声明装饰器 @router.post：路由
def term_to_ontology( # 调用 term_to_ontology：执行对应业务步骤
    term_id: int, # 字段 term_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.to_ontology(db, term_id, user.id, user.username, user.max_clearance))  # 返回最高密级权限，作为本步骤输出


@router.post("/terms/batch-to-ontology")  # 声明装饰器 @router.post：路由
def batch_to_ontology( # 调用 batch_to_ontology：执行对应业务步骤
    body: BatchOntologyBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.batch_to_ontology( # 调用 batch_to_ontology：执行对应业务步骤
        db, body.term_ids or [], body.all, user.id, user.username, user.max_clearance,  # 处理最高密级权限、请求体
    ))


@router.get("/ontology/nodes")  # 声明装饰器 @router.get：路由
def ontology_nodes( # 调用 ontology_nodes：执行对应业务步骤
    layer: str | None = None, search: str | None = None,  # 设定 本体层级：本体层级
    page: int = 1, limit: int = 100,  # 设定 页码：分页上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    limit = min(max(limit, 1), 500)  # 接收分页上限入参，供本步骤按该维度处理
    return ok(svc.ontology_nodes(db, layer, search, limit, (page - 1) * limit))  # 返回分页上限、本体层级、页码，作为本步骤输出


@router.post("/ontology/govern")  # 声明装饰器 @router.post：路由
def govern_ontology( # 调用 govern_ontology：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """幂等治理：合并重复主名、补领域归属、补本体链接与语义边。"""
    from app.domain.services import ontology_governance_service as gov  # 引入 app.domain.services：提供本模块所需的基础能力
    return ok(gov.govern(db, user_id=user.id, user_name=user.username))  # 返回操作人名称、操作人标识，作为本步骤输出


@router.post("/graph/rebuild-relations")  # 声明装饰器 @router.post：路由、图谱
def rebuild_graph_relations( # 调用 rebuild_graph_relations：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """幂等重建实例间共现语义关系（修复图谱稀疏）。"""
    from app.domain.services import graph_relation_service as grs  # 引入 app.domain.services：提供本模块所需的基础能力
    return ok(grs.rebuild_instance_relations(db, user_id=user.id, user_name=user.username))  # 返回操作人名称、操作人标识，作为本步骤输出


# ---------- 术语定向抽取 ----------
@router.post("/term-extraction/jobs", status_code=202)
def create_term_extraction( # 调用 create_term_extraction：执行对应业务步骤
    body: TermExtractionCreate,  # 处理请求体
    idempotency_key: str = Header(..., alias="Idempotency-Key"),  # 设定 幂等键：别名
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.run_term_extraction( # 调用 run_term_extraction：执行对应业务步骤
        db, document_id=body.document_id, version_id=body.version_id, terms=body.terms,  # 设定 文档归属：文档归属、版本归属、请求体
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,  # 设定 操作人标识：最高密级权限、操作人名称
    ))


@router.get("/term-extraction/jobs/{job_id}")  # 声明装饰器 @router.get：要素抽取、路由、运行术语库
def get_term_extraction_job( # 调用 get_term_extraction_job：执行对应业务步骤
    job_id: int, # 字段 job_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    job = repo.get_term_job(db, job_id) # 调用 get_term_job：执行对应业务步骤
    if not job:  # 条件判定：not job:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("任务不存在")  # 抛出异常：NotFoundError("任务不存在")，中止当前流程并向上层传播
    return ok(job) # 调用 ok：执行对应业务步骤


@router.get("/term-extraction/jobs/{job_id}/results")  # 声明装饰器 @router.get：要素抽取、路由、运行术语库
def term_extraction_results( # 调用 term_extraction_results：执行对应业务步骤
    job_id: int, # 字段 job_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    ejob_id = repo.get_term_job_extraction_id(db, job_id) # 调用 get_term_job_extraction_id：执行对应业务步骤
    if not ejob_id:  # 条件判定：not ejob_id:，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("任务不存在")  # 抛出异常：NotFoundError("任务不存在")，中止当前流程并向上层传播
    return ok({"items": repo.list_term_results(db, ejob_id)})  # 返回数据条目，作为本步骤输出


@router.post("/term-extraction/jobs/{job_id}/to-instances")  # 声明装饰器 @router.post：要素抽取、路由、运行术语库
def term_results_to_instances( # 调用 term_results_to_instances：执行对应业务步骤
    job_id: int, # 字段 job_id，定义数据结构契约
    body: ToInstancesBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    return ok(svc.save_term_results_to_instances( # 调用 save_term_results_to_instances：执行对应业务步骤
        db, job_id, body.result_ids, body.all, body.classification,  # 处理密级、请求体
        user.id, user.username, user.max_clearance,  # 处理最高密级权限
    ))


# ---------- 严格视图投影 ----------
@router.get("/view-facets")
def view_facets( # 调用 view_facets：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    """视图选择维度：领域 / 类型 / 链路。"""
    return ok(projection_service.facets(db, user.max_clearance))  # 返回最高密级权限，作为本步骤输出


@router.get("/views/{view_code}/projection")  # 声明装饰器 @router.get：DoDAF 视图码、路由
def view_projection( # 调用 view_projection：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    domain: str | None = None,  # 设定 领域来源：领域来源
    type: str | None = None, # 接口入参 type，由调用方按契约传入
    link: str | None = None, # 接口入参 link，由调用方按契约传入
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    return ok(projection_service.projection( # 调用 projection：执行对应业务步骤
        db, view_code, user.max_clearance, domain=domain, data_type=type, link=link))  # 设定 最高密级权限、DoDAF 视图码：领域来源


@router.get("/views/{view_code}/edits")  # 声明装饰器 @router.get：DoDAF 视图码、路由
def get_view_edits( # 调用 get_view_edits：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    """读取视图人工修订层（节点坐标/标签、手工关系）。"""
    return ok(view_edit_repo.load(db, view_code))  # 返回DoDAF 视图码，作为本步骤输出


@router.post("/views/{view_code}/edits")  # 声明装饰器 @router.post：DoDAF 视图码、路由
def save_view_edits( # 调用 save_view_edits：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    body: ViewEditsBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    # 实例数据校核闸门：通过后才写入知识库修订层
    validation = view_edit_validation.validate_or_raise(db, body.nodes, body.edges, view_code)
    before = view_edit_repo.load(db, view_code)  # 设定 before：DoDAF 视图码
    after = view_edit_repo.save(db, view_code, body.nodes, body.edges, user.id)  # 设定 after：DoDAF 视图码、请求体
    # 同步回写实例数据本体：已绑定/有主键的节点改名与关系变更真正写回知识库
    sync = view_data_sync.sync_edits(db, view_code, body.nodes, body.edges, user.id)
    audit_after = {**after,  # 记录审计：留痕操作主体、前后值与密级
                   "_validation": {"conforms": validation.conforms,  # 处理校核验证、七要素合规校验
                   "violations": [v.__dict__ for v in validation.violations]},  # 处理校核验证、校核违规项
                   "_dataSync": sync.to_dict()} # 映射 _dataSync → sync.to_dict()，用于筛选与中文展示
    audit_service.record(  # 记录审计：审计服务
        db, user.id, user.username, "view_edits_save", "dodaf_view", # 按业务契约完成当前步骤处理
        resource_id=view_code, before=before, after=audit_after, clearance=0,  # 记录审计：密级权限、DoDAF 视图码
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok({**after, "dataSync": sync.to_dict(), # 调用 to_dict：执行对应业务步骤
               "validation": {"conforms": validation.conforms,  # 处理校核验证、七要素合规校验
                              "violations": [v.__dict__ for v in validation.violations]}})  # 处理校核验证、校核违规项


@router.post("/views/{view_code}/edits/reset")  # 声明装饰器 @router.post：DoDAF 视图码、路由
def reset_view_edits( # 调用 reset_view_edits：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    before = view_edit_repo.load(db, view_code)  # 设定 before：DoDAF 视图码
    view_edit_repo.reset(db, view_code)  # 执行调用：DoDAF 视图码
    audit_service.record(  # 记录审计：审计服务
        db, user.id, user.username, "view_edits_reset", "dodaf_view", # 按业务契约完成当前步骤处理
        resource_id=view_code, before=before, after={"nodes": [], "edges": []}, clearance=0,  # 设定 resource_id：密级权限、DoDAF 视图码
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok({"nodes": [], "edges": []}) # 调用 ok：执行对应业务步骤


# ---------- 视图节点 → 知识库对象绑定 ----------
@router.get("/views/{view_code}/bindings")
def get_view_bindings( # 调用 get_view_bindings：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    """读取视图节点绑定映射（节点 → 实例/本体/术语）。"""
    return ok({"bindings": view_bindings.load(db, view_code)})  # 返回DoDAF 视图码，作为本步骤输出


@router.post("/views/{view_code}/bindings")  # 声明装饰器 @router.post：DoDAF 视图码、路由
def bind_view_node( # 调用 bind_view_node：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    body: NodeBindingBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """把无主键节点绑定到已有实例/本体/术语，之后编辑即改数据本体。"""
    if body.objectType not in ("instance", "ontology", "term"):  # 条件判定：知识实例、运行术语库、请求体，命中后进入对应处理分支
        from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise BadRequestError("objectType 须为 instance / ontology / term")  # 抛出异常：知识实例、运行术语库，中止当前流程并向上层传播
    if not view_bindings.object_exists(db, body.objectType, body.objectId):  # 条件判定：请求体，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("绑定的知识库对象不存在或已删除")  # 抛出异常：NotFoundError("绑定的知识库对象不存在或已删除")，中止当前流程并向上层传播
    label = view_bindings.object_label(db, body.objectType, body.objectId)  # 设定 中文字段标签映射：请求体
    result = view_bindings.bind(db, view_code, body.nodeId, body.objectType,  # 设定 结果：DoDAF 视图码、请求体
                                body.objectId, label, user.id)  # 处理中文字段标签映射、请求体
    audit_service.record(  # 记录审计：审计服务
        db, user.id, user.username, "view_node_bind", "dodaf_view", # 按业务契约完成当前步骤处理
        resource_id=view_code, before=None, after=result, clearance=0,  # 设定 resource_id：密级权限、DoDAF 视图码、结果
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(result)  # 返回结果，作为本步骤输出


@router.delete("/views/{view_code}/bindings/{node_id}")  # 声明装饰器 @router.delete：DoDAF 视图码、路由
def unbind_view_node( # 调用 unbind_view_node：执行对应业务步骤
    view_code: str,  # 处理DoDAF 视图码
    node_id: str, # 字段 node_id，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    removed = view_bindings.unbind(db, view_code, node_id)  # 设定 removed：DoDAF 视图码
    audit_service.record(  # 记录审计：审计服务
        db, user.id, user.username, "view_node_unbind", "dodaf_view", # 按业务契约完成当前步骤处理
        resource_id=view_code, before={"nodeId": node_id}, after={"removed": removed}, clearance=0,  # 设定 resource_id：密级权限、DoDAF 视图码
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok({"removed": removed}) # 调用 ok：执行对应业务步骤


# ---------- 全要素语义网 ----------
SEMANTIC_EDIT_KEY = "__semantic__"


@router.get("/graph/edits")  # 声明装饰器 @router.get：路由、图谱
def get_graph_edits( # 调用 get_graph_edits：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    """读取全要素语义网的人工编辑层（节点坐标/标签/尺寸/颜色、手工关系）。"""
    return ok(view_edit_repo.load(db, SEMANTIC_EDIT_KEY)) # 调用 load：执行对应业务步骤


@router.post("/graph/edits")  # 声明装饰器 @router.post：路由、图谱
def save_graph_edits( # 调用 save_graph_edits：执行对应业务步骤
    body: ViewEditsBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """保存语义网人工编辑层：投影修订 + 已绑定节点的数据本体回写。写入前经实例数据校核。"""
    validation = view_edit_validation.validate_or_raise(db, body.nodes, body.edges, SEMANTIC_EDIT_KEY)  # 设定 校核验证：实例数据校核闸门、请求体
    before = view_edit_repo.load(db, SEMANTIC_EDIT_KEY) # 调用 load：执行对应业务步骤
    after = view_edit_repo.save(db, SEMANTIC_EDIT_KEY, body.nodes, body.edges, user.id)  # 设定 after：请求体
    sync = view_data_sync.sync_edits(db, SEMANTIC_EDIT_KEY, body.nodes, body.edges, user.id)  # 设定 sync：请求体
    audit_after = {**after,  # 记录审计：留痕操作主体、前后值与密级
                   "_validation": {"conforms": validation.conforms,  # 处理校核验证、七要素合规校验
                   "violations": [v.__dict__ for v in validation.violations]},  # 处理校核验证、校核违规项
                   "_dataSync": sync.to_dict()} # 映射 _dataSync → sync.to_dict()，用于筛选与中文展示
    audit_service.record(  # 记录审计：审计服务
        db, user.id, user.username, "graph_edits_save", "semantic_graph", # 按业务契约完成当前步骤处理
        resource_id=SEMANTIC_EDIT_KEY, before=before, after=audit_after, clearance=0,  # 记录审计：密级权限
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok({**after, "dataSync": sync.to_dict(), # 调用 to_dict：执行对应业务步骤
               "validation": {"conforms": validation.conforms,  # 处理校核验证、七要素合规校验
                              "violations": [v.__dict__ for v in validation.violations]}})  # 处理校核验证、校核违规项


@router.post("/graph/edits/reset")  # 声明装饰器 @router.post：路由、图谱
def reset_graph_edits( # 调用 reset_graph_edits：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    """清空语义网人工编辑层，恢复布局算法默认位置。"""
    before = view_edit_repo.load(db, SEMANTIC_EDIT_KEY) # 调用 load：执行对应业务步骤
    view_edit_repo.reset(db, SEMANTIC_EDIT_KEY) # 调用 reset：执行对应业务步骤
    audit_service.record(  # 记录审计：审计服务
        db, user.id, user.username, "graph_edits_reset", "semantic_graph", # 按业务契约完成当前步骤处理
        resource_id=SEMANTIC_EDIT_KEY, before=before, after={"nodes": [], "edges": []}, clearance=0,  # 设定 resource_id：密级权限
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok({"nodes": [], "edges": []}) # 调用 ok：执行对应业务步骤


@router.get("/graph/dictionary")  # M44：全系统统一双语字典（含权威英→中内容译名）
def graph_dictionary(db: Session = Depends(get_db),  # 注入数据库会话
                     _: CurrentUser = Depends(get_current_user)):  # 已登录用户
    """供列表页、下拉框与详情卡复用权威中英字典，口径与图谱完全一致。"""
    from app.domain.services import bilingual_dict_service as bds  # 延迟导入避免循环依赖
    return ok(bds.dictionary(db))  # 返回全量双语字典


@router.get("/graph")  # 声明装饰器 @router.get：路由、图谱
def graph_data( # 调用 graph_data：执行对应业务步骤
    domain: str | None = None,  # 设定 领域来源：领域来源
    viewCode: str | None = None, # 接口入参 viewCode，由调用方按契约传入
    layer: str | None = None,  # 设定 本体层级：本体层级
    keyword: str | None = None, # 接口入参 keyword，由调用方按契约传入
    taskCode: str | None = None, # 接口入参 taskCode，由调用方按契约传入
    maxNodes: int = 400, # 接口入参 maxNodes，由调用方按契约传入
    maxTasks: int = 120, # 接口入参 maxTasks，由调用方按契约传入
    showWeak: bool = False, # 接口入参 showWeak，由调用方按契约传入
    documentId: int | None = None,  # 设定 文档标识：文档标识
    focus: str = "instance",  # 观察口径：instance/ontology/term/statement/full
    statementLimit: int = 400,  # M42：语义网联动规定级条目上限
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    return ok(repo.graph_data( # 调用 graph_data：执行对应业务步骤
        db, max_clearance=user.max_clearance, domain=domain, view_code=viewCode,  # 设定 最高密级权限：最高密级权限、DoDAF 视图码、领域来源
        layer=layer, keyword=keyword, max_nodes=min(max(1, maxNodes), 10000),  # M40：解除 1000 硬上限，支持全量实例展示
        task_code=taskCode, max_tasks=min(max(1, maxTasks), 500),  # 设定 ART 任务码：ART 任务码
        include_weak=showWeak, document_id=documentId,  # 设定 include_weak：文档归属、文档标识
        focus=focus if focus in ("instance", "ontology", "term", "statement", "full") else "instance",  # 限定合法口径
        statement_limit=min(max(1, statementLimit), 2000),  # 规定级条目展示上限
    ))


@router.get("/graph/documents")  # 声明装饰器 @router.get：路由、图谱
def graph_documents( # 调用 graph_documents：执行对应业务步骤
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    """图谱中出现的条令/文档清单（含实例数），供前端按文档筛选图谱。"""
    return ok({"items": repo.graph_documents(db, max_clearance=user.max_clearance)})  # 返回最高密级权限、数据条目，作为本步骤输出


@router.get("/graph/subgraph")  # 声明装饰器 @router.get：路由、图谱
def graph_subgraph( # 调用 graph_subgraph：执行对应业务步骤
    nodeKey: str, # 字段 nodeKey，定义数据结构契约
    hops: int = 2, # 接口入参 hops，由调用方按契约传入
    relations: str | None = None, # 接口入参 relations，由调用方按契约传入
    maxNodes: int = 600, # 接口入参 maxNodes，由调用方按契约传入
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    """按起点/跳数/链路类型裁剪子图。relations 为逗号分隔的 type 或 relation。"""
    rels = [x.strip() for x in (relations or "").split(",") if x.strip()] # 调用 strip：执行对应业务步骤
    return ok(repo.graph_subgraph( # 调用 graph_subgraph：执行对应业务步骤
        db, node_key=nodeKey, hops=min(max(1, hops), 4), relations=rels, # 调用 max：执行对应业务步骤
        max_clearance=user.max_clearance, max_nodes=min(max(1, maxNodes), 1200),  # 接收最高密级权限入参，供本步骤按该维度处理
    ))


@router.get("/graph/node/{kind}/{ref_id}")  # 声明装饰器 @router.get：路由、图谱、节点
def graph_node( # 调用 graph_node：执行对应业务步骤
    kind: str, ref_id: int, # 字段 kind，定义数据结构契约
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(get_current_user), # 接口入参 user，由调用方按契约传入
):
    return ok(repo.graph_neighbor(db, kind, ref_id, user.max_clearance))  # 返回最高密级权限，作为本步骤输出

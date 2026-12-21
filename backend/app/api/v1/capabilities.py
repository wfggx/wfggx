"""M9 能力扩展端点：文档属性 / 译文 / 术语↔本体 / 术语抽取 / 语义网。

挂载在 documents prefix 下（属性/译文/术语对齐）与独立 prefix（术语/本体/语义网）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.services import capabilities_service as svc
from app.domain.services import audit_service, projection_service, translation_service
from app.domain.services import view_data_sync, view_edit_validation
from app.infrastructure.repositories import capabilities_repo as repo, view_edit_repo
from app.infrastructure.repositories import view_binding_repo as view_bindings
from app.schemas.capabilities import (
    AttributesPatch, BatchOntologyBody, NodeBindingBody, TermCreate, TermExtractionCreate, TermUpdate,
    ToInstancesBody, ToTermsBody, TranslationGenerate, TranslationUpdate, ViewEditsBody,
)

# ---------- 文档子资源（挂在 /documents 语义下，独立 router 聚合路径） ----------
doc_router = APIRouter(prefix="/documents", tags=["capabilities-doc"])


@doc_router.get("/{document_id}/attributes")
def get_attributes(
    document_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return ok(svc.get_attributes(db, document_id, user.max_clearance))


@doc_router.patch("/{document_id}/attributes")
def patch_attributes(
    document_id: int,
    body: AttributesPatch,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    data = body.model_dump(by_alias=False, exclude_none=True)
    return ok(svc.patch_attributes(db, document_id, data, user.id, user.username, user.max_clearance))


@doc_router.get("/{document_id}/translations")
def list_translations(
    document_id: int,
    targetLang: str | None = None,
    page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    limit = min(max(limit, 1), 200)
    items, total = repo.list_translations(db, document_id, targetLang, limit, (page - 1) * limit,
                                          user.max_clearance)
    return ok({"items": items, "total": total, "page": page, "limit": limit})


@doc_router.get("/{document_id}/translations/compare")
def compare_translation_segments(
    document_id: int,
    targetLang: str | None = None,
    page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """逐段对照：以原文段落为骨架，左右对齐译文（含未翻译段落）。"""
    limit = min(max(limit, 1), 200)
    items, total = repo.compare_segments(
        db, document_id, targetLang, limit, (page - 1) * limit, user.max_clearance)
    return ok({"items": items, "total": total, "page": page, "limit": limit})


@doc_router.post("/{document_id}/translations/generate")
def generate_translations(
    document_id: int,
    body: TranslationGenerate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(translation_service.generate(
        db, document_id=document_id, version_id=body.version_id,
        target_lang=body.target_lang, method=body.method, limit=body.limit,
        user_id=user.id, user_name=user.username,
    ))


@doc_router.put("/{document_id}/translations/{translation_id}")
def update_translation(
    document_id: int,
    translation_id: int,
    body: TranslationUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    t = repo.get_translation(db, translation_id, user.max_clearance)
    if not t or t["documentId"] != document_id:
        from app.core.errors import NotFoundError
        raise NotFoundError("译文不存在")
    before = {"status": t.get("status"), "translatedText": t.get("translatedText")}
    updated = repo.update_translation(db, document_id, translation_id,
                                      body.translated_text, body.status)
    audit_service.record(db, user.id, user.username, "translation_update", "translation",
                         resource_id=str(translation_id), before=before,
                         after={"status": updated.get("status"),
                                "translatedText": (updated.get("translatedText") or "")[:200]},
                         clearance=0)
    db.commit()
    return ok(updated)


# ---------- 抽取结果 → 术语 ----------
@doc_router.post("/{document_id}/translations/{translation_id}/approve")
def approve_translation(
    document_id: int, translation_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    t = repo.get_translation(db, translation_id, user.max_clearance)
    if not t or t["documentId"] != document_id:
        from app.core.errors import NotFoundError
        raise NotFoundError("译文不存在")
    before = {"status": t.get("status"), "translatedText": t.get("translatedText")}
    updated = repo.update_translation(db, document_id, translation_id,
                                      t["translatedText"], "approved")
    audit_service.record(db, user.id, user.username, "translation_approve", "translation",
                         resource_id=str(translation_id), before=before,
                         after={"status": "approved", "translatedText": (t.get("translatedText") or "")[:200]},
                         clearance=0)
    db.commit()
    return ok(updated)


# 独立 prefix：术语 / 本体 / 语义网 / 投影
router = APIRouter(tags=["capabilities"])


@router.post("/extraction/jobs/{job_id}/to-terms")
def extraction_to_terms(
    job_id: int,
    body: ToTermsBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.adopt_results_to_terms(
        db, job_id, body.result_ids, body.all, user.id, user.username, user.max_clearance,
    ))


@router.get("/terms")
def list_terms(
    search: str | None = None, language: str | None = None,
    workflowStatus: str | None = None,
    page: int = 1, limit: int = 50,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    limit = min(max(limit, 1), 200)
    return ok(svc.list_terms(db, search, language, limit, (page - 1) * limit,
                             user.max_clearance, workflowStatus))


@router.post("/terms", status_code=201)
def create_term(
    body: TermCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.create_term(
        db, canonical=body.canonical, language=body.language, definition=body.definition,
        domain=body.domain, classification=body.classification, alts=body.alts,
        user_id=user.id, user_name=user.username,
    ))


@router.patch("/terms/{term_id}")
def update_term(
    term_id: int,
    body: TermUpdate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.update_term(
        db, term_id, canonical=body.canonical, label_en=body.label_en,
        definition=body.definition, domain=body.domain,
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,
    ))


@router.post("/terms/{term_id}/confirm")
def confirm_term(
    term_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.confirm_term(db, term_id, user.id, user.username, user.max_clearance))


@router.post("/terms/{term_id}/to-ontology")
def term_to_ontology(
    term_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.to_ontology(db, term_id, user.id, user.username, user.max_clearance))


@router.post("/terms/batch-to-ontology")
def batch_to_ontology(
    body: BatchOntologyBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.batch_to_ontology(
        db, body.term_ids or [], body.all, user.id, user.username, user.max_clearance,
    ))


@router.get("/ontology/nodes")
def ontology_nodes(
    layer: str | None = None, search: str | None = None,
    page: int = 1, limit: int = 100,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    limit = min(max(limit, 1), 500)
    return ok(svc.ontology_nodes(db, layer, search, limit, (page - 1) * limit))


@router.post("/ontology/govern")
def govern_ontology(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """幂等治理：合并重复主名、补领域归属、补本体链接与语义边。"""
    from app.domain.services import ontology_governance_service as gov
    return ok(gov.govern(db, user_id=user.id, user_name=user.username))


@router.post("/graph/rebuild-relations")
def rebuild_graph_relations(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """幂等重建实例间共现语义关系（修复图谱稀疏）。"""
    from app.domain.services import graph_relation_service as grs
    return ok(grs.rebuild_instance_relations(db, user_id=user.id, user_name=user.username))


# ---------- 术语定向抽取 ----------
@router.post("/term-extraction/jobs", status_code=202)
def create_term_extraction(
    body: TermExtractionCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.run_term_extraction(
        db, document_id=body.document_id, version_id=body.version_id, terms=body.terms,
        user_id=user.id, user_name=user.username, max_clearance=user.max_clearance,
    ))


@router.get("/term-extraction/jobs/{job_id}")
def get_term_extraction_job(
    job_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    job = repo.get_term_job(db, job_id)
    if not job:
        from app.core.errors import NotFoundError
        raise NotFoundError("任务不存在")
    return ok(job)


@router.get("/term-extraction/jobs/{job_id}/results")
def term_extraction_results(
    job_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    ejob_id = repo.get_term_job_extraction_id(db, job_id)
    if not ejob_id:
        from app.core.errors import NotFoundError
        raise NotFoundError("任务不存在")
    return ok({"items": repo.list_term_results(db, ejob_id)})


@router.post("/term-extraction/jobs/{job_id}/to-instances")
def term_results_to_instances(
    job_id: int,
    body: ToInstancesBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    return ok(svc.save_term_results_to_instances(
        db, job_id, body.result_ids, body.all, body.classification,
        user.id, user.username, user.max_clearance,
    ))


# ---------- 严格视图投影 ----------
@router.get("/view-facets")
def view_facets(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """视图选择维度：领域 / 类型 / 链路。"""
    return ok(projection_service.facets(db, user.max_clearance))


@router.get("/views/{view_code}/projection")
def view_projection(
    view_code: str,
    domain: str | None = None,
    type: str | None = None,
    link: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return ok(projection_service.projection(
        db, view_code, user.max_clearance, domain=domain, data_type=type, link=link))


@router.get("/views/{view_code}/edits")
def get_view_edits(
    view_code: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """读取视图人工修订层（节点坐标/标签、手工关系）。"""
    return ok(view_edit_repo.load(db, view_code))


@router.post("/views/{view_code}/edits")
def save_view_edits(
    view_code: str,
    body: ViewEditsBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    # 实例数据校核闸门：通过后才写入知识库修订层
    validation = view_edit_validation.validate_or_raise(db, body.nodes, body.edges, view_code)
    before = view_edit_repo.load(db, view_code)
    after = view_edit_repo.save(db, view_code, body.nodes, body.edges, user.id)
    # 同步回写实例数据本体：已绑定/有主键的节点改名与关系变更真正写回知识库
    sync = view_data_sync.sync_edits(db, view_code, body.nodes, body.edges, user.id)
    audit_after = {**after,
                   "_validation": {"conforms": validation.conforms,
                   "violations": [v.__dict__ for v in validation.violations]},
                   "_dataSync": sync.to_dict()}
    audit_service.record(
        db, user.id, user.username, "view_edits_save", "dodaf_view",
        resource_id=view_code, before=before, after=audit_after, clearance=0,
    )
    db.commit()
    return ok({**after, "dataSync": sync.to_dict(),
               "validation": {"conforms": validation.conforms,
                              "violations": [v.__dict__ for v in validation.violations]}})


@router.post("/views/{view_code}/edits/reset")
def reset_view_edits(
    view_code: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    before = view_edit_repo.load(db, view_code)
    view_edit_repo.reset(db, view_code)
    audit_service.record(
        db, user.id, user.username, "view_edits_reset", "dodaf_view",
        resource_id=view_code, before=before, after={"nodes": [], "edges": []}, clearance=0,
    )
    db.commit()
    return ok({"nodes": [], "edges": []})


# ---------- 视图节点 → 知识库对象绑定 ----------
@router.get("/views/{view_code}/bindings")
def get_view_bindings(
    view_code: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """读取视图节点绑定映射（节点 → 实例/本体/术语）。"""
    return ok({"bindings": view_bindings.load(db, view_code)})


@router.post("/views/{view_code}/bindings")
def bind_view_node(
    view_code: str,
    body: NodeBindingBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """把无主键节点绑定到已有实例/本体/术语，之后编辑即改数据本体。"""
    if body.objectType not in ("instance", "ontology", "term"):
        from app.core.errors import BadRequestError
        raise BadRequestError("objectType 须为 instance / ontology / term")
    if not view_bindings.object_exists(db, body.objectType, body.objectId):
        from app.core.errors import NotFoundError
        raise NotFoundError("绑定的知识库对象不存在或已删除")
    label = view_bindings.object_label(db, body.objectType, body.objectId)
    result = view_bindings.bind(db, view_code, body.nodeId, body.objectType,
                                body.objectId, label, user.id)
    audit_service.record(
        db, user.id, user.username, "view_node_bind", "dodaf_view",
        resource_id=view_code, before=None, after=result, clearance=0,
    )
    db.commit()
    return ok(result)


@router.delete("/views/{view_code}/bindings/{node_id}")
def unbind_view_node(
    view_code: str,
    node_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    removed = view_bindings.unbind(db, view_code, node_id)
    audit_service.record(
        db, user.id, user.username, "view_node_unbind", "dodaf_view",
        resource_id=view_code, before={"nodeId": node_id}, after={"removed": removed}, clearance=0,
    )
    db.commit()
    return ok({"removed": removed})


# ---------- 全要素语义网 ----------
SEMANTIC_EDIT_KEY = "__semantic__"


@router.get("/graph/edits")
def get_graph_edits(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """读取全要素语义网的人工编辑层（节点坐标/标签/尺寸/颜色、手工关系）。"""
    return ok(view_edit_repo.load(db, SEMANTIC_EDIT_KEY))


@router.post("/graph/edits")
def save_graph_edits(
    body: ViewEditsBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """保存语义网人工编辑层：投影修订 + 已绑定节点的数据本体回写。写入前经实例数据校核。"""
    validation = view_edit_validation.validate_or_raise(db, body.nodes, body.edges, SEMANTIC_EDIT_KEY)
    before = view_edit_repo.load(db, SEMANTIC_EDIT_KEY)
    after = view_edit_repo.save(db, SEMANTIC_EDIT_KEY, body.nodes, body.edges, user.id)
    sync = view_data_sync.sync_edits(db, SEMANTIC_EDIT_KEY, body.nodes, body.edges, user.id)
    audit_after = {**after,
                   "_validation": {"conforms": validation.conforms,
                   "violations": [v.__dict__ for v in validation.violations]},
                   "_dataSync": sync.to_dict()}
    audit_service.record(
        db, user.id, user.username, "graph_edits_save", "semantic_graph",
        resource_id=SEMANTIC_EDIT_KEY, before=before, after=audit_after, clearance=0,
    )
    db.commit()
    return ok({**after, "dataSync": sync.to_dict(),
               "validation": {"conforms": validation.conforms,
                              "violations": [v.__dict__ for v in validation.violations]}})


@router.post("/graph/edits/reset")
def reset_graph_edits(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role_at_least("engineer")),
):
    """清空语义网人工编辑层，恢复布局算法默认位置。"""
    before = view_edit_repo.load(db, SEMANTIC_EDIT_KEY)
    view_edit_repo.reset(db, SEMANTIC_EDIT_KEY)
    audit_service.record(
        db, user.id, user.username, "graph_edits_reset", "semantic_graph",
        resource_id=SEMANTIC_EDIT_KEY, before=before, after={"nodes": [], "edges": []}, clearance=0,
    )
    db.commit()
    return ok({"nodes": [], "edges": []})


@router.get("/graph")
def graph_data(
    domain: str | None = None,
    viewCode: str | None = None,
    layer: str | None = None,
    keyword: str | None = None,
    taskCode: str | None = None,
    maxNodes: int = 400,
    maxTasks: int = 120,
    showWeak: bool = False,
    documentId: int | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return ok(repo.graph_data(
        db, max_clearance=user.max_clearance, domain=domain, view_code=viewCode,
        layer=layer, keyword=keyword, max_nodes=min(max(1, maxNodes), 1000),
        task_code=taskCode, max_tasks=min(max(1, maxTasks), 500),
        include_weak=showWeak, document_id=documentId,
    ))


@router.get("/graph/documents")
def graph_documents(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """图谱中出现的条令/文档清单（含实例数），供前端按文档筛选图谱。"""
    return ok({"items": repo.graph_documents(db, max_clearance=user.max_clearance)})


@router.get("/graph/subgraph")
def graph_subgraph(
    nodeKey: str,
    hops: int = 2,
    relations: str | None = None,
    maxNodes: int = 600,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """按起点/跳数/链路类型裁剪子图。relations 为逗号分隔的 type 或 relation。"""
    rels = [x.strip() for x in (relations or "").split(",") if x.strip()]
    return ok(repo.graph_subgraph(
        db, node_key=nodeKey, hops=min(max(1, hops), 4), relations=rels,
        max_clearance=user.max_clearance, max_nodes=min(max(1, maxNodes), 1200),
    ))


@router.get("/graph/node/{kind}/{ref_id}")
def graph_node(
    kind: str, ref_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    return ok(repo.graph_neighbor(db, kind, ref_id, user.max_clearance))

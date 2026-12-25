"""v1 路由聚合。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from fastapi import APIRouter  # 引入 fastapi：API 路由

from app.api.v1 import (acceptance, alignment, auth, capabilities, chat, documents, domain_ontology,  # 引入 app.api.v1：上线验收、术语对齐
                        extraction, impact, instances, lifecycle, ontology_graph, ops, provenance,  # 处理本体图谱结构、九维来源契约、要素抽取、影响分析、运行指标
                        review, standard_terminology, statements, subsets, system, views)  # 处理复核与条令知识条目

api_router = APIRouter()  # 设定 api_router：API 路由
api_router.include_router(auth.router)  # 执行调用：路由
# M9 能力扩展：必须先于 documents.router，避免 /{document_id} 通配吞掉子资源
api_router.include_router(capabilities.doc_router)
api_router.include_router(capabilities.router)  # 执行调用：路由
api_router.include_router(domain_ontology.router)  # 执行调用：路由
api_router.include_router(ontology_graph.router)  # 执行调用：本体图谱结构、路由
api_router.include_router(standard_terminology.router)  # 执行调用：路由
api_router.include_router(documents.router)  # 执行调用：路由
api_router.include_router(alignment.router)  # 执行调用：术语对齐、路由
api_router.include_router(alignment.decision_router)  # 执行调用：术语对齐
api_router.include_router(extraction.router)  # 执行调用：要素抽取、路由
api_router.include_router(review.router)  # 执行调用：复核、路由
api_router.include_router(review.conflict_router)  # 执行调用：复核
api_router.include_router(lifecycle.router)  # 执行调用：路由
api_router.include_router(instances.router)  # 执行调用：路由
api_router.include_router(provenance.router)  # 执行调用：九维来源契约、路由
api_router.include_router(views.router)  # 执行调用：路由
api_router.include_router(subsets.router)  # 执行调用：路由
api_router.include_router(impact.router)  # 执行调用：路由、影响分析
api_router.include_router(ops.router)  # 执行调用：路由、运行指标
api_router.include_router(acceptance.router)  # 执行调用：上线验收、路由
api_router.include_router(statements.router)  # M41：条令知识条目（规定级检索与修订）
api_router.include_router(chat.router)  # 执行调用：路由
api_router.include_router(system.router)  # 执行调用：路由

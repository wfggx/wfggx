"""v1 路由聚合。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (acceptance, alignment, auth, capabilities, chat, documents, domain_ontology,
                        extraction, impact, instances, lifecycle, ontology_graph, ops, provenance,
                        review, standard_terminology, subsets, system, views)

api_router = APIRouter()
api_router.include_router(auth.router)
# M9 能力扩展：必须先于 documents.router，避免 /{document_id} 通配吞掉子资源
api_router.include_router(capabilities.doc_router)
api_router.include_router(capabilities.router)
api_router.include_router(domain_ontology.router)
api_router.include_router(ontology_graph.router)
api_router.include_router(standard_terminology.router)
api_router.include_router(documents.router)
api_router.include_router(alignment.router)
api_router.include_router(alignment.decision_router)
api_router.include_router(extraction.router)
api_router.include_router(review.router)
api_router.include_router(review.conflict_router)
api_router.include_router(lifecycle.router)
api_router.include_router(instances.router)
api_router.include_router(provenance.router)
api_router.include_router(views.router)
api_router.include_router(subsets.router)
api_router.include_router(impact.router)
api_router.include_router(ops.router)
api_router.include_router(acceptance.router)
api_router.include_router(chat.router)
api_router.include_router(system.router)

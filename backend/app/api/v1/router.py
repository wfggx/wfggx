"""v1 路由聚合。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (acceptance, alignment, auth, documents, extraction, impact,
                        instances, lifecycle, ops, review, subsets, system, views)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(alignment.router)
api_router.include_router(alignment.decision_router)
api_router.include_router(extraction.router)
api_router.include_router(review.router)
api_router.include_router(review.conflict_router)
api_router.include_router(lifecycle.router)
api_router.include_router(instances.router)
api_router.include_router(views.router)
api_router.include_router(subsets.router)
api_router.include_router(impact.router)
api_router.include_router(ops.router)
api_router.include_router(acceptance.router)
api_router.include_router(system.router)

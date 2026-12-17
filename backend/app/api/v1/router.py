"""v1 路由聚合。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import alignment, auth, documents, extraction, system

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(alignment.router)
api_router.include_router(alignment.decision_router)
api_router.include_router(extraction.router)
api_router.include_router(system.router)

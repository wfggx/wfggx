"""条令知识工程平台 · FastAPI 应用入口。

职责：创建 app、注册中间件/异常处理/路由、启动迁移与种子初始化。
业务逻辑不在此文件。
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_handler,
    validation_handler,
)
from app.core.logging import configure_logging, get_logger, log_event, new_request_id, request_id_var
from app.db.migrate import migrate
from app.db.session import SessionLocal, engine
from app.domain.services import domain_ontology_service

settings = get_settings()
logger = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging("DEBUG" if settings.debug else "INFO")
    applied = migrate(engine)
    log_event(logger, 20, "startup", migrations=applied, env=settings.env)
    # 任务领域本体幂等自举：首次启动把 ADRP 1-03 任务清单编译为 L1 领域本体。
    try:
        with SessionLocal() as db:
            domain = domain_ontology_service.ensure_built(db)
            log_event(logger, 20, "domain_ontology_ready", **domain)
    except Exception as exc:  # noqa: BLE001 - 自举失败不阻断服务，可在运维中心重建
        log_event(logger, 30, "domain_ontology_bootstrap_failed", error=str(exc))
    yield
    log_event(logger, 20, "shutdown")


app = FastAPI(
    title=settings.app_name,
    version="1.0.0-production",
    description="内网条令知识工程平台 · M0+M1 地基。统一信封 {code,data,message}，",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """注入 request_id；记录访问日志（不含敏感头）。"""
    rid = new_request_id()
    token = request_id_var.set(rid)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        log_event(logger, 20, "http_request", method=request.method,
                  path=request.url.path, status=response.status_code)
        return response
    finally:
        request_id_var.reset(token)


# 全局异常处理：客户端只看到规范化错误
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_handler)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/openapi.json", include_in_schema=False)
def openapi_override():
    return app.openapi()

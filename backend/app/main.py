"""条令知识工程平台 · FastAPI 应用入口。

职责：创建 app、注册中间件/异常处理/路由、启动迁移与种子初始化。
业务逻辑不在此文件。
"""
from __future__ import annotations

from contextlib import asynccontextmanager

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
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
    # 内部标准术语集幂等自举：中英双语六类要素 + DM2 领域本体骨架。
    try:
        from app.domain.services import standard_terminology_service
        with SessionLocal() as db:
            std = standard_terminology_service.ensure_built(db)
            log_event(logger, 20, "standard_terminology_ready", **std)
    except Exception as exc:  # noqa: BLE001 - 自举失败不阻断服务，可手动重建
        log_event(logger, 30, "standard_terminology_bootstrap_failed", error=str(exc))
    # 默认管理员幂等初始化：客户部署用空库启动时自动创建 admin，
    # 让 DEFAULT_ADMIN_PASSWORD 真正生效（否则 Docker 起来后无人能登录）。
    try:
        from sqlalchemy import text as _text
        from app.core.security import hash_password
        _admin_user = os.getenv("DEFAULT_ADMIN_USER", "admin")
        _admin_pwd = os.getenv("DEFAULT_ADMIN_PASSWORD")
        if not _admin_pwd and settings.env == "production":
            log_event(logger, 30, "default_admin_skipped",
                      reason="生产环境未设置 DEFAULT_ADMIN_PASSWORD，请手动初始化管理员")
        elif _admin_pwd:
            with SessionLocal() as db:
                _exists = db.execute(_text("SELECT 1 FROM users WHERE username=:u"),
                                     {"u": _admin_user}).first()
                if not _exists:
                    db.execute(_text(
                        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,"
                        "created_at,updated_at) VALUES(:u,:dn,:ph,'admin',3,1,datetime('now'),datetime('now'))"
                    ), {"u": _admin_user, "dn": "系统管理员", "ph": hash_password(_admin_pwd)})
                    db.commit()
                    log_event(logger, 20, "default_admin_created", username=_admin_user)
    except Exception as exc:  # noqa: BLE001 - 管理员创建失败不阻断服务（可手动 init_db.py）
        log_event(logger, 30, "default_admin_init_failed", error=str(exc))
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


# ---- 生产同源托管前端构建产物（可选）----
# 客户部署时把 npm run build 产物放到 frontend/dist，设置 SERVE_FRONTEND=1 后，
# 后端单端口同时提供 API 与前端页面；开发模式（默认）不启用，避免影响 Vite dev。
if os.getenv("SERVE_FRONTEND", "0") == "1":
    _frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if (_frontend_dist / "index.html").exists():
        _assets = _frontend_dist / "assets"
        if _assets.exists():
            app.mount("/assets", StaticFiles(directory=str(_assets)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def _spa_fallback(full_path: str):
            # API 路径不存在时不要返回 HTML，交给框架抛 404 JSON
            if full_path.startswith("api/") or full_path == "api":
                from fastapi import HTTPException
                raise HTTPException(status_code=404, detail="Not Found")
            # 静态目录内命中的真实文件优先（如 favicon 等）
            candidate = (_frontend_dist / full_path).resolve()
            if candidate.is_file() and str(candidate).startswith(str(_frontend_dist.resolve())):
                return FileResponse(str(candidate))
            return FileResponse(str(_frontend_dist / "index.html"))
        log_event(logger, 20, "frontend_served", dist=str(_frontend_dist))
    else:
        log_event(logger, 30, "frontend_dist_missing", dist=str(_frontend_dist))

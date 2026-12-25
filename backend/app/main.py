"""条令知识工程平台 · FastAPI 应用入口。

职责：创建 app、注册中间件/异常处理/路由、启动迁移与种子初始化。
业务逻辑不在此文件。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from contextlib import asynccontextmanager  # 引入 contextlib：提供本模块所需的基础能力

import os  # 引入 os：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from fastapi import FastAPI, Request  # 引入 fastapi：提供本模块所需的基础能力
from fastapi.exceptions import RequestValidationError  # 引入 fastapi.exceptions：提供本模块所需的基础能力
from fastapi.responses import FileResponse  # 引入 fastapi.responses：文件响应
from fastapi.staticfiles import StaticFiles  # 引入 fastapi.staticfiles：提供本模块所需的基础能力
from starlette.exceptions import HTTPException as StarletteHTTPException  # 引入 starlette.exceptions：HTTP 异常

from app.api.v1.router import api_router  # 引入 app.api.v1.router：提供本模块所需的基础能力
from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.errors import (  # 引入 app.core.errors：提供本模块所需的基础能力
    AppError, # 按业务契约完成当前步骤处理
    app_error_handler, # 按业务契约完成当前步骤处理
    http_exception_handler, # 按业务契约完成当前步骤处理
    unhandled_handler, # 按业务契约完成当前步骤处理
    validation_handler, # 按业务契约完成当前步骤处理
)
from app.core.logging import configure_logging, get_logger, log_event, new_request_id, request_id_var  # 引入 app.core.logging：提供本模块所需的基础能力
from app.db.migrate import migrate  # 引入 app.db.migrate：提供本模块所需的基础能力
from app.db.session import SessionLocal, engine  # 引入 app.db.session：数据库会话工厂
from app.domain.services import domain_ontology_service  # 引入 app.domain.services：领域本体服务

settings = get_settings() # 调用 get_settings：执行对应业务步骤
logger = get_logger("app") # 初始化模块日志器，用于运行留痕与故障追踪


@asynccontextmanager # 按业务契约完成当前步骤处理
async def lifespan(app: FastAPI): # 调用 lifespan：执行对应业务步骤
    configure_logging("DEBUG" if settings.debug else "INFO") # 按业务契约完成当前步骤处理
    applied = migrate(engine) # 调用 migrate：执行对应业务步骤
    log_event(logger, 20, "startup", migrations=applied, env=settings.env) # 调用 log_event：执行对应业务步骤
    # 交付包真实快照自举：空库首次启动导入真实知识图谱（不含条令全文与密钥）
    try:
        from app.domain.services import kg_seed_service  # 引入快照自举服务
        with SessionLocal() as db:  # 上下文管理：数据库会话工厂
            seeded = kg_seed_service.ensure_seeded(db)  # 空库导入
            log_event(logger, 20, "kg_seed_ready", **seeded)  # 记录导入统计
    except Exception as exc:  # noqa: BLE001 - 导入失败不阻断服务
        log_event(logger, 30, "kg_seed_failed", error=str(exc))  # 调用 str：转换为字符串
    # 任务领域本体幂等自举：首次启动把 ADRP 1-03 任务清单编译为 L1 领域本体。
    try:
        with SessionLocal() as db:  # 上下文管理：数据库会话工厂
            domain = domain_ontology_service.ensure_built(db)  # 设定 领域来源：领域本体服务
            log_event(logger, 20, "domain_ontology_ready", **domain)  # 执行调用：领域来源
    except Exception as exc:  # noqa: BLE001 - 自举失败不阻断服务，可在运维中心重建
        log_event(logger, 30, "domain_ontology_bootstrap_failed", error=str(exc)) # 调用 str：转换为字符串
    # 内部标准术语集幂等自举：中英双语六类要素 + DM2 领域本体骨架。
    try:
        from app.domain.services import standard_terminology_service  # 引入 app.domain.services：标准术语主数据服务
        with SessionLocal() as db:  # 上下文管理：数据库会话工厂
            std = standard_terminology_service.ensure_built(db)  # 设定 std：标准术语主数据服务
            log_event(logger, 20, "standard_terminology_ready", **std) # 调用 log_event：执行对应业务步骤
    except Exception as exc:  # noqa: BLE001 - 自举失败不阻断服务，可手动重建
        log_event(logger, 30, "standard_terminology_bootstrap_failed", error=str(exc)) # 调用 str：转换为字符串
    # 真实实例关系幂等自举：从证据同段共现与 DM2 本体边派生，保证 52 视图与问答有真实关系
    try:
        from app.domain.services import instance_relation_service  # 引入真实实例关系服务
        with SessionLocal() as db:  # 上下文管理：数据库会话工厂
            rels = instance_relation_service.ensure(db)  # 空库首次自动构建真实关系
            log_event(logger, 20, "instance_relations_ready", **rels)  # 记录关系构建统计
    except Exception as exc:  # noqa: BLE001 - 关系构建失败不阻断服务，可在运维中心重建
        log_event(logger, 30, "instance_relations_bootstrap_failed", error=str(exc))  # 调用 str：转换为字符串
    # 视图真实关系挂接幂等自举：按 dodaf_view.rel_codes_json 把已有真实关系挂到对应视图
    try:
        from app.domain.services import view_coverage_service  # 引入视图覆盖服务
        with SessionLocal() as db:  # 上下文管理：数据库会话工厂
            coverage = view_coverage_service.ensure(db)  # 幂等补齐视图归属
            log_event(logger, 20, "view_coverage_ready", **coverage)  # 记录挂接统计
    except Exception as exc:  # noqa: BLE001 - 挂接失败不阻断服务启动
        log_event(logger, 30, "view_coverage_bootstrap_failed", error=str(exc))  # 记录失败原因
    # 中文标准名幂等回填：只用标准术语集已有权威译名，不臆造、不改写原文证据
    try:
        from app.domain.services import bilingual_label_service  # 引入双语标签服务
        with SessionLocal() as db:  # 上下文管理：数据库会话工厂
            labels = bilingual_label_service.ensure(db)  # 回填中文主名
            log_event(logger, 20, "bilingual_labels_ready", **labels)  # 记录回填统计
    except Exception as exc:  # noqa: BLE001 - 回填失败不阻断服务启动
        log_event(logger, 30, "bilingual_labels_bootstrap_failed", error=str(exc))  # 记录失败原因
    # 默认管理员幂等初始化：客户部署用空库启动时自动创建 admin，
    # 让 DEFAULT_ADMIN_PASSWORD 真正生效（否则 Docker 起来后无人能登录）。
    try:
        from sqlalchemy import text as _text  # 引入 sqlalchemy：提供本模块所需的基础能力
        from app.core.security import hash_password  # 引入 app.core.security：提供本模块所需的基础能力
        _admin_user = os.getenv("DEFAULT_ADMIN_USER", "admin") # 调用 getenv：执行对应业务步骤
        _admin_pwd = os.getenv("DEFAULT_ADMIN_PASSWORD") # 调用 getenv：执行对应业务步骤
        if not _admin_pwd and settings.env == "production":  # 条件判定：not _admin_pwd and settings.env == "productio，命中后进入对应处理分支
            log_event(logger, 30, "default_admin_skipped", # 调用 log_event：执行对应业务步骤
                      reason="生产环境未设置 DEFAULT_ADMIN_PASSWORD，请手动初始化管理员") # 设定 reason：保存当前步骤处理结果
        elif _admin_pwd:  # 条件判定：f _admin_pwd:，命中后进入对应处理分支
            with SessionLocal() as db:  # 上下文管理：数据库会话工厂
                _exists = db.execute(_text("SELECT 1 FROM users WHERE username=:u"), # 调用 _text：执行对应业务步骤
                                     {"u": _admin_user}).first() # 调用 first：执行对应业务步骤
                if not _exists:  # 条件判定：not _exists:，命中后进入对应处理分支
                    db.execute(_text(  # 执行数据库：按业务条件操作真实数据
                        "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,"  # 处理最高密级权限、角色
                        "created_at,updated_at) VALUES(:u,:dn,:ph,'admin',3,1,datetime('now'),datetime('now'))"  # 处理创建时间、更新时间
                    ), {"u": _admin_user, "dn": "系统管理员", "ph": hash_password(_admin_pwd)}) # 调用 hash_password：执行对应业务步骤
                    db.commit()  # 提交事务，使本次变更与审计记录原子落库
                    log_event(logger, 20, "default_admin_created", username=_admin_user) # 调用 log_event：执行对应业务步骤
    except Exception as exc:  # noqa: BLE001 - 管理员创建失败不阻断服务（可手动 init_db.py）
        log_event(logger, 30, "default_admin_init_failed", error=str(exc)) # 调用 str：转换为字符串
    yield  # 处理yield
    log_event(logger, 20, "shutdown") # 调用 log_event：执行对应业务步骤


app = FastAPI( # 初始化 API 路由与接口分组
    title=settings.app_name,  # 设定 标题：标题
    version="1.0.0-production",  # 设定 版本：版本
    description="内网条令知识工程平台 · M0+M1 地基。统一信封 {code,data,message}，",  # 设定 description：编码
    lifespan=lifespan, # 设定 lifespan：保存当前步骤处理结果
)


@app.middleware("http")  # 声明装饰器 @app.middleware：附加路由、校验或缓存等横切能力
async def request_context(request: Request, call_next):  # 定义 request_context：HTTP 请求封装
    """注入 request_id；记录访问日志（不含敏感头）。"""
    rid = new_request_id() # 调用 new_request_id：执行对应业务步骤
    token = request_id_var.set(rid)  # 设定 令牌：令牌
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        response = await call_next(request)  # 设定 响应：HTTP 请求封装
        response.headers["X-Request-ID"] = rid  # 设定 响应、请求头：响应、请求头
        log_event(logger, 20, "http_request", method=request.method, # 传入或设定 对应字段：HTTP 请求封装
                  path=request.url.path, status=response.status_code)  # 设定 path：响应、HTTP 请求封装、状态
        return response  # 返回响应，作为本步骤输出
    finally:  # 执行收尾清理，确保资源释放与状态一致
        request_id_var.reset(token)  # 执行调用：令牌


# 全局异常处理：客户端只看到规范化错误
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_handler) # 调用 add_exception_handler：执行对应业务步骤
app.add_exception_handler(StarletteHTTPException, http_exception_handler) # 调用 add_exception_handler：执行对应业务步骤
app.add_exception_handler(Exception, unhandled_handler) # 调用 add_exception_handler：执行对应业务步骤

app.include_router(api_router, prefix=settings.api_prefix) # 调用 include_router：执行对应业务步骤


@app.get("/openapi.json", include_in_schema=False)  # 声明装饰器 @app.get：附加路由、校验或缓存等横切能力
def openapi_override(): # 调用 openapi_override：执行对应业务步骤
    return app.openapi() # 调用 openapi：执行对应业务步骤


# ---- 生产同源托管前端构建产物（可选）----
# 客户部署时把 npm run build 产物放到 frontend/dist，设置 SERVE_FRONTEND=1 后，
# 后端单端口同时提供 API 与前端页面；开发模式（默认）不启用，避免影响 Vite dev。
if os.getenv("SERVE_FRONTEND", "0") == "1":
    _frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist" # 调用 resolve：执行对应业务步骤
    if (_frontend_dist / "index.html").exists():  # 条件判定：(_frontend_dist / "index.html").exists():，命中后进入对应处理分支
        _assets = _frontend_dist / "assets" # 设定 _assets：保存当前步骤处理结果
        if _assets.exists():  # 条件判定：_assets.exists():，命中后进入对应处理分支
            app.mount("/assets", StaticFiles(directory=str(_assets)), name="assets") # 传入或设定 对应字段：名称

        @app.get("/{full_path:path}", include_in_schema=False)  # 声明装饰器 @app.get：附加路由、校验或缓存等横切能力
        def _spa_fallback(full_path: str): # 调用 _spa_fallback：执行对应业务步骤
            # API 路径不存在时不要返回 HTML，交给框架抛 404 JSON
            if full_path.startswith("api/") or full_path == "api":
                from fastapi import HTTPException  # 引入 fastapi：HTTP 异常
                raise HTTPException(status_code=404, detail="Not Found")  # 抛出异常：HTTP 异常，中止当前流程并向上层传播
            # 静态目录内命中的真实文件优先（如 favicon 等）
            candidate = (_frontend_dist / full_path).resolve()
            if candidate.is_file() and str(candidate).startswith(str(_frontend_dist.resolve())):  # 条件判定：candidate.is_file() and str(candidate).starts，命中后进入对应处理分支
                return FileResponse(str(candidate))  # 返回文件响应，作为本步骤输出
            return FileResponse(str(_frontend_dist / "index.html"))  # 返回文件响应，作为本步骤输出
        log_event(logger, 20, "frontend_served", dist=str(_frontend_dist)) # 调用 str：转换为字符串
    else:  # 兜底分支：上述条件均未命中时执行
        log_event(logger, 30, "frontend_dist_missing", dist=str(_frontend_dist)) # 调用 str：转换为字符串

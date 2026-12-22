"""对话助手端点（M19）：会话管理 + 多轮问答 + 场景上下文。

所有检索都经 chat_service，密级从 CurrentUser 强制注入，前端不可伪造。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from typing import Any  # 引入 typing：提供本模块所需的基础能力

from fastapi import APIRouter, Depends  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel, Field  # 引入 pydantic：请求/响应模型、字段约束
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, get_current_user  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import NotFoundError, ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import chat_service  # 引入 app.domain.services：提供本模块所需的基础能力
from app.infrastructure.repositories import chat_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

router = APIRouter(prefix="/chat", tags=["chat"])  # 设定 路由：API 路由


class ChatAsk(BaseModel):  # 定义类 ChatAsk：请求/响应模型
    message: str = Field(min_length=1, max_length=2000)  # 设定 message: str：字段约束
    sessionId: int | None = None # 接口入参 sessionId，由调用方按契约传入
    context: dict[str, Any] = Field(default_factory=dict) # 接口入参 context，由调用方按契约传入


class SessionCreate(BaseModel):  # 定义类 SessionCreate：请求/响应模型
    title: str = "新对话"  # 设定 标题：标题
    context: dict[str, Any] = Field(default_factory=dict) # 接口入参 context，由调用方按契约传入


class SessionPatch(BaseModel):  # 定义类 SessionPatch：请求/响应模型
    title: str | None = None  # 设定 标题：标题
    context: dict[str, Any] | None = None # 接口入参 context，由调用方按契约传入


@router.get("/sessions")  # 声明装饰器 @router.get：路由
def list_sessions(db: Session = Depends(get_db),  # 定义 list_sessions：依赖注入
                  user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    return ok(chat_repo.list_sessions(db, user.id)) # 调用 list_sessions：执行对应业务步骤


@router.post("/sessions", status_code=201)  # 声明装饰器 @router.post：路由
def create_session(body: SessionCreate, db: Session = Depends(get_db),  # 定义 create_session：依赖注入、请求体
                   user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    return ok(chat_repo.create_session(db, user_id=user.id, title=body.title,  # 返回操作人标识、标题、请求体，作为本步骤输出
                                       context=body.context))  # 设定 context：请求体


@router.get("/sessions/{session_id}")  # 声明装饰器 @router.get：路由
def get_session(session_id: int, db: Session = Depends(get_db),  # 定义 get_session：依赖注入
                user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    s = chat_repo.get_session(db, session_id, user.id) # 调用 get_session：执行对应业务步骤
    if not s:  # 条件判定：not s:，命中后进入对应处理分支
        raise NotFoundError("会话不存在")  # 抛出异常：NotFoundError("会话不存在")，中止当前流程并向上层传播
    s["messages"] = chat_repo.list_messages(db, session_id, user.id) # 调用 list_messages：执行对应业务步骤
    return ok(s) # 调用 ok：执行对应业务步骤


@router.patch("/sessions/{session_id}")  # 声明装饰器 @router.patch：路由
def patch_session(session_id: int, body: SessionPatch, db: Session = Depends(get_db),  # 定义 patch_session：依赖注入、请求体
                  user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    s = chat_repo.update_session(db, session_id, user.id, title=body.title, context=body.context)  # 设定 s：标题、请求体
    if not s:  # 条件判定：not s:，命中后进入对应处理分支
        raise NotFoundError("会话不存在")  # 抛出异常：NotFoundError("会话不存在")，中止当前流程并向上层传播
    return ok(s) # 调用 ok：执行对应业务步骤


@router.delete("/sessions/{session_id}")  # 声明装饰器 @router.delete：路由
def delete_session(session_id: int, db: Session = Depends(get_db),  # 定义 delete_session：依赖注入
                   user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    if not chat_repo.delete_session(db, session_id, user.id):  # 条件判定：not chat_repo.delete_session(db, session_id, ，命中后进入对应处理分支
        raise NotFoundError("会话不存在")  # 抛出异常：NotFoundError("会话不存在")，中止当前流程并向上层传播
    return ok({"deleted": session_id}) # 调用 ok：执行对应业务步骤


@router.post("/ask")  # 声明装饰器 @router.post：路由
def ask(body: ChatAsk, db: Session = Depends(get_db),  # 定义 ask：依赖注入、请求体
        user: CurrentUser = Depends(get_current_user)): # 接口入参 user，由调用方按契约传入
    """一轮问答：规则识别意图 → 确定性检索 → 模型组织 → 落库。"""
    ctx = dict(body.context or {})  # 设定 ctx：请求体
    ctx["maxClearance"] = user.max_clearance  # 强制注入，防前端伪造
    return ok(chat_service.answer(db, user_id=user.id, message=body.message,  # 返回操作人标识、请求体，作为本步骤输出
                                  session_id=body.sessionId, context=ctx))  # 设定 session_id：请求体


@router.get("/capabilities")  # 声明装饰器 @router.get：路由
def capabilities(_: CurrentUser = Depends(get_current_user)):  # 定义 capabilities：依赖注入
    """助手能力清单（供前端渲染引导问题）。"""
    return ok({ # 调用 ok：执行对应业务步骤
        "intents": chat_service.chat_tools.INTENT_LABELS, # 映射 intents → chat_service.chat_tools.INTENT_LABELS，用于筛选与中文展示
        "pageHints": chat_service.chat_tools.PAGE_HINTS, # 映射 pageHints → chat_service.chat_tools.PAGE_HINTS，用于筛选与中文展示
        "model": _settings_model(),  # 处理模型
    })


def _settings_model() -> str: # 调用 _settings_model：执行对应业务步骤
    from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
    return get_settings().ollama_model # 调用 get_settings：执行对应业务步骤

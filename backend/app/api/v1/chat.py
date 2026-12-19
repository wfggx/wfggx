"""对话助手端点（M19）：会话管理 + 多轮问答 + 场景上下文。

所有检索都经 chat_service，密级从 CurrentUser 强制注入，前端不可伪造。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user
from app.core.errors import NotFoundError, ok
from app.db.session import get_db
from app.domain.services import chat_service
from app.infrastructure.repositories import chat_repo

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatAsk(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    sessionId: int | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class SessionCreate(BaseModel):
    title: str = "新对话"
    context: dict[str, Any] = Field(default_factory=dict)


class SessionPatch(BaseModel):
    title: str | None = None
    context: dict[str, Any] | None = None


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    return ok(chat_repo.list_sessions(db, user.id))


@router.post("/sessions", status_code=201)
def create_session(body: SessionCreate, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(get_current_user)):
    return ok(chat_repo.create_session(db, user_id=user.id, title=body.title,
                                       context=body.context))


@router.get("/sessions/{session_id}")
def get_session(session_id: int, db: Session = Depends(get_db),
                user: CurrentUser = Depends(get_current_user)):
    s = chat_repo.get_session(db, session_id, user.id)
    if not s:
        raise NotFoundError("会话不存在")
    s["messages"] = chat_repo.list_messages(db, session_id, user.id)
    return ok(s)


@router.patch("/sessions/{session_id}")
def patch_session(session_id: int, body: SessionPatch, db: Session = Depends(get_db),
                  user: CurrentUser = Depends(get_current_user)):
    s = chat_repo.update_session(db, session_id, user.id, title=body.title, context=body.context)
    if not s:
        raise NotFoundError("会话不存在")
    return ok(s)


@router.delete("/sessions/{session_id}")
def delete_session(session_id: int, db: Session = Depends(get_db),
                   user: CurrentUser = Depends(get_current_user)):
    if not chat_repo.delete_session(db, session_id, user.id):
        raise NotFoundError("会话不存在")
    return ok({"deleted": session_id})


@router.post("/ask")
def ask(body: ChatAsk, db: Session = Depends(get_db),
        user: CurrentUser = Depends(get_current_user)):
    """一轮问答：规则识别意图 → 确定性检索 → 模型组织 → 落库。"""
    ctx = dict(body.context or {})
    ctx["maxClearance"] = user.max_clearance  # 强制注入，防前端伪造
    return ok(chat_service.answer(db, user_id=user.id, message=body.message,
                                  session_id=body.sessionId, context=ctx))


@router.get("/capabilities")
def capabilities(_: CurrentUser = Depends(get_current_user)):
    """助手能力清单（供前端渲染引导问题）。"""
    return ok({
        "intents": chat_service.chat_tools.INTENT_LABELS,
        "pageHints": chat_service.chat_tools.PAGE_HINTS,
        "model": _settings_model(),
    })


def _settings_model() -> str:
    from app.core.config import get_settings
    return get_settings().ollama_model

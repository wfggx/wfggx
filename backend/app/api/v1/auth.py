"""认证端点：登录、刷新、当前用户、用户管理。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_role_at_least
from app.core.errors import ok
from app.db.session import get_db
from app.domain.clearance import CLEARANCE_LABELS
from app.domain.services import auth_service
from app.schemas.auth import CreateUserRequest, LoginRequest, RefreshRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    data = auth_service.authenticate(
        db, payload.username, payload.password, ip
    )
    data["user"]["clearanceLabel"] = CLEARANCE_LABELS.get(data["user"]["max_clearance"], "")
    return ok(data)


@router.post("/refresh")
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    from app.core import security
    from app.core.errors import UnauthorizedError

    claims = security.decode_token(payload.refresh_token, expected_type="refresh")
    uid = int(claims["sub"])
    row = db.execute(
        text(
            "SELECT token_hash, revoked_at FROM refresh_token WHERE user_id=:u "
            "ORDER BY id DESC LIMIT 1"
        ),
        {"u": uid},
    ).mappings().first()
    if not row or row["revoked_at"] or row["token_hash"] != security.hash_token(payload.refresh_token):
        raise UnauthorizedError("刷新令牌无效")
    user = db.execute(
        text("SELECT * FROM users WHERE id=:id AND active=1"),
        {"id": uid},
    ).mappings().first()
    if not user:
        raise UnauthorizedError("用户不可用")
    access = security.create_access_token(
        user["id"], user["username"], user["role"], user["max_clearance"]
    )
    return ok({"accessToken": access, "tokenType": "Bearer"})


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    return ok({
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "maxClearance": user.max_clearance,
        "clearanceLabel": CLEARANCE_LABELS.get(user.max_clearance, ""),
    })


@router.post("/users")
def create_user(
    payload: CreateUserRequest,
    db: Session = Depends(get_db),
    actor: CurrentUser = Depends(require_role_at_least("admin")),
):
    user = auth_service.create_user(
        db, payload.username, payload.display_name, payload.password,
        payload.role, payload.max_clearance, actor.id, actor.username,
    )
    return ok({"id": user["id"], "username": user["username"]})

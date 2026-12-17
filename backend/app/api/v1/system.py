"""系统端点：健康检查、就绪检查、统计快照。"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user
from app.core.config import get_settings
from app.core.errors import ok
from app.db.session import get_db
from app.db.migrate import applied_versions

router = APIRouter(tags=["system"])
_settings = get_settings()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """存活 + DB/LLM 通道/数据规模状态。"""
    try:
        db_status = "ok" if db.execute(text("SELECT 1")).scalar_one() == 1 else "error"
    except Exception:
        db_status = "error"
    counts: dict[str, int] = {}
    try:
        for table in ("users", "document", "instance", "audit_log"):
            counts[table] = db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
    except Exception:
        pass
    # AI 通道与熔断状态（继承：health 反映当前通道）
    try:
        from app.domain.services.extraction_service import llm_status
        ai = llm_status()
    except Exception:
        ai = {"channel": _settings.llm_mode, "breakers": {}}
    return ok({
        "status": "healthy" if db_status == "ok" else "degraded",
        "db": db_status,
        "llm_channel": _settings.llm_mode,
        "ai": ai,
        "data_scale": counts,
        "ts": datetime.now(timezone.utc).isoformat(),
    })


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    """就绪：迁移是否全部应用。"""
    applied = applied_versions(db.get_bind())
    return ok({"ready": bool(applied), "applied_migrations": sorted(applied)})


@router.get("/me/stats")
def my_stats(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """当前用户可见范围内统计（密级过滤，防侧信道）。"""
    visible_docs = db.execute(
        text("SELECT COUNT(*) FROM document WHERE deleted_at IS NULL AND classification <= :mc"),
        {"mc": user.max_clearance},
    ).scalar_one()
    pending_review = db.execute(
        text("SELECT COUNT(*) FROM review_queue WHERE status='pending' AND classification <= :mc"),
        {"mc": user.max_clearance},
    ).scalar_one()
    return ok({"visible_documents": visible_docs, "pending_review": pending_review})

"""审计服务：append-only 审计写入（第七篇 §审计要求）。

覆盖登录/导入/复核/发布/密级变更/导出/权限变更。
审计表由 DDL 触发器禁止 UPDATE/DELETE。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger

logger = get_logger(__name__)


def record(
    db: Session,
    actor_id: int | None,
    actor_name: str,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    before: dict | None = None,
    after: dict | None = None,
    clearance: int | None = None,
    ip: str | None = None,
) -> None:
    """写一条审计日志。调用方负责事务提交。"""
    now = datetime.now(timezone.utc).isoformat()
    db.execute(
        text(
            "INSERT INTO audit_log(actor_id,actor_name,action,resource_type,resource_id,"
            "before_json,after_json,clearance,ip,created_at) "
            "VALUES (:aid,:an,:act,:rt,:rid,:bj,:aj,:cl,:ip,:ca)"
        ),
        {
            "aid": actor_id,
            "an": actor_name,
            "act": action,
            "rt": resource_type,
            "rid": str(resource_id) if resource_id is not None else None,
            "bj": json.dumps(before, ensure_ascii=False) if before is not None else None,
            "aj": json.dumps(after, ensure_ascii=False) if after is not None else None,
            "cl": clearance,
            "ip": ip,
            "ca": now,
        },
    )

"""数据库迁移执行器（Phase 2：可回滚迁移的版本化脚本）。

- 按文件名顺序执行 db/migrations/*.sql，记录 schema_migrations 版本。
- 迁移在事务内执行，失败整体回滚。
- 幂等：已应用的版本跳过。
"""
from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.logging import get_logger

logger = get_logger(__name__)
# backend/app/db/migrate.py -> backend/db/migrations（与部署脚本、文档同目录）
_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"


def _split_statements(sql: str) -> list[str]:
    """按分号拆分语句，忽略简单注释行；SQLite 触发器体含分号，使用行尾分号智能切分。"""
    # 去掉整行注释，但保留 DDL 中的 -- 行内说明之外的可执行语句
    lines = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        lines.append(line)
    cleaned = "\n".join(lines)
    # 触发器 BEGIN...END; 需整体保留：用状态机
    statements: list[str] = []
    buf: list[str] = []
    in_trigger = False
    for line in cleaned.splitlines():
        buf.append(line)
        upper = line.upper()
        if re.search(r"\bCREATE\s+TRIGGER\b", upper):
            in_trigger = True
        if in_trigger and re.search(r"\bEND\s*;", upper):
            in_trigger = False
        if not in_trigger and line.rstrip().endswith(";"):
            stmt = "\n".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def applied_versions(engine: Engine) -> set[str]:
    with engine.connect() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
        ))
        conn.commit()
        rows = conn.execute(text("SELECT version FROM schema_migrations")).scalars().all()
    return set(rows)


def migrate(engine: Engine) -> list[str]:
    """执行所有未应用的迁移，返回本次应用的版本列表。"""
    from datetime import datetime, timezone

    applied = applied_versions(engine)
    pending = sorted(
        p for p in _MIGRATIONS_DIR.glob("*.sql") if p.stem not in applied
    )
    just_applied: list[str] = []
    for path in pending:
        version = path.stem
        sql = path.read_text(encoding="utf-8")
        statements = _split_statements(sql)
        logger.info("执行迁移 %s（%d 条语句）", version, len(statements))
        with engine.begin() as conn:
            for stmt in statements:
                conn.execute(text(stmt))
            conn.execute(
                text("INSERT INTO schema_migrations(version, applied_at) VALUES (:v, :t)"),
                {"v": version, "t": datetime.now(timezone.utc).isoformat()},
            )
        just_applied.append(version)
        logger.info("迁移 %s 完成", version)
    return just_applied

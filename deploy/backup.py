"""数据库每日备份脚本（第 12 章：每日备份 + 保留 30 天）。

用法：python deploy/backup.py
建议由系统定时任务每日调用。备份文件含审计表，加密存放由运维层负责。
数据库路径优先取环境变量 DB_PATH，未设置时回退到 backend/data/kg.db，
与后端运行时配置保持一致（兼容 kg_real.db 等自定义库）。
"""
from __future__ import annotations

import os
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_DB = PROJECT / "backend" / "data" / "kg.db"
_env_db = os.getenv("DB_PATH")
DB_PATH = Path(_env_db) if _env_db else DEFAULT_DB
if not DB_PATH.is_absolute():
    DB_PATH = PROJECT / "backend" / _env_db
BACKUP_DIR = DB_PATH.parent / "backups"
RETENTION_DAYS = 30


def backup() -> Path:
    if not DB_PATH.exists():
        raise SystemExit(f"数据库不存在: {DB_PATH}")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"kg_{ts}.db"
    # 使用 SQLite 在线备份 API，保证一致性（含 WAL 内容）
    src = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
    cleanup()
    return dest


def cleanup() -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    for f in BACKUP_DIR.glob("kg_*.db"):
        mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff:
            f.unlink()


if __name__ == "__main__":
    target = backup()
    print(f"备份完成: {target}")

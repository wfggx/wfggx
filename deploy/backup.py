"""数据库每日备份脚本（第 12 章：每日备份 + 保留 30 天）。

用法：python deploy/backup.py
建议由系统定时任务每日调用。备份文件含审计表，加密存放由运维层负责。
数据库路径优先取环境变量 DB_PATH，未设置时回退到 backend/data/kg.db，
与后端运行时配置保持一致（兼容 kg_real.db 等自定义库）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import os  # 引入 os：提供本模块所需的基础能力
import shutil  # 引入 shutil：提供本模块所需的基础能力
import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
from datetime import datetime, timedelta, timezone  # 引入 datetime：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

PROJECT = Path(__file__).resolve().parents[1] # 定义模块级常量 PROJECT，约束处理边界
DEFAULT_DB = PROJECT / "backend" / "data" / "kg.db" # 定义模块级常量 DEFAULT_DB，约束处理边界
_env_db = os.getenv("DB_PATH") # 调用 getenv：执行对应业务步骤
DB_PATH = Path(_env_db) if _env_db else DEFAULT_DB # 定义模块级常量 DB_PATH，约束处理边界
if not DB_PATH.is_absolute():  # 条件判定：not DB_PATH.is_absolute():，命中后进入对应处理分支
    DB_PATH = PROJECT / "backend" / _env_db # 定义模块级常量 DB_PATH，约束处理边界
BACKUP_DIR = DB_PATH.parent / "backups" # 定义模块级常量 BACKUP_DIR，约束处理边界
RETENTION_DAYS = 30 # 定义模块级常量 RETENTION_DAYS，约束处理边界


def backup() -> Path:  # 定义 backup：备份
    if not DB_PATH.exists():  # 条件判定：not DB_PATH.exists():，命中后进入对应处理分支
        raise SystemExit(f"数据库不存在: {DB_PATH}")  # 抛出异常：SystemExit(f"数据库不存在: {DB_PATH}")，中止当前流程并向上层传播
    BACKUP_DIR.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") # 调用 strftime：执行对应业务步骤
    dest = BACKUP_DIR / f"kg_{ts}.db" # 设定 dest：保存当前步骤处理结果
    # 使用 SQLite 在线备份 API，保证一致性（含 WAL 内容）
    src = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    dst = sqlite3.connect(dest) # 调用 connect：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        src.backup(dst)  # 执行调用：备份
    finally:  # 执行收尾清理，确保资源释放与状态一致
        src.close() # 调用 close：执行对应业务步骤
        dst.close() # 调用 close：执行对应业务步骤
    cleanup() # 调用 cleanup：执行对应业务步骤
    return dest # 返回当前计算或渲染结果


def cleanup() -> None: # 调用 cleanup：执行对应业务步骤
    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS) # 调用 timedelta：执行对应业务步骤
    for f in BACKUP_DIR.glob("kg_*.db"):  # 遍历处理：f in BACKUP_DIR.glob("kg_*.db"):，逐项执行下方逻辑
        mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc) # 调用 stat：执行对应业务步骤
        if mtime < cutoff:  # 条件判定：mtime < cutoff:，命中后进入对应处理分支
            f.unlink() # 调用 unlink：执行对应业务步骤


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    target = backup()  # 设定 target：备份
    print(f"备份完成: {target}") # 按业务契约完成当前步骤处理

"""数据库初始化：迁移 -> 种子 -> 默认管理员。可重复执行（幂等）。

用法：python init_db.py
默认管理员仅首次创建，密码来自环境变量 DEFAULT_ADMIN_PASSWORD，
未提供时使用开发默认值（仅 development 环境允许）。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.migrate import migrate
from app.db.seed import seed_all, verify_seed
from app.db.session import engine
from sqlalchemy import text


def ensure_default_admin() -> str:
    settings = get_settings()
    username = os.getenv("DEFAULT_ADMIN_USER", "admin")
    password = os.getenv("DEFAULT_ADMIN_PASSWORD")
    if not password:
        if settings.env == "production":
            raise RuntimeError("生产环境必须设置 DEFAULT_ADMIN_PASSWORD")
        password = "Admin@12345"
    with engine.begin() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM users WHERE username=:u"), {"u": username}
        ).first()
        if exists:
            return "exists"
        conn.execute(
            text(
                "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,"
                "created_at,updated_at) VALUES(:u,:dn,:ph,'admin',3,1,datetime('now'),datetime('now'))"
            ),
            {"u": username, "dn": "系统管理员", "ph": hash_password(password)},
        )
    return "created"


def main() -> None:
    applied = migrate(engine)
    print(f"[1/3] 迁移完成: {applied or '已是最新'}")
    report = seed_all(engine)
    print(f"[2/3] 种子校验: passed={report['passed']} | "
          f"viewpoints={report['viewpoints']} views={report['views']} "
          f"coverage={report['coverage']} gap三件套={report['gap_triplet_ok']} "
          f"contracts={report['contracts']} impl={report['impl_status']}")
    if not report["passed"]:
        raise SystemExit("种子数据断言未通过，初始化中止")
    admin_state = ensure_default_admin()
    print(f"[3/3] 默认管理员: {admin_state}")
    print("数据库初始化完成。")


if __name__ == "__main__":
    main()

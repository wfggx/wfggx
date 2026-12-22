"""数据库初始化：迁移 -> 种子 -> 默认管理员。可重复执行（幂等）。

用法：python init_db.py
默认管理员仅首次创建，密码来自环境变量 DEFAULT_ADMIN_PASSWORD，
未提供时使用开发默认值（仅 development 环境允许）。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import os  # 引入 os：提供本模块所需的基础能力
import sys  # 引入 sys：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

sys.path.insert(0, str(Path(__file__).resolve().parent)) # 调用 resolve：执行对应业务步骤

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.security import hash_password  # 引入 app.core.security：提供本模块所需的基础能力
from app.db.migrate import migrate  # 引入 app.db.migrate：提供本模块所需的基础能力
from app.db.seed import seed_all, verify_seed  # 引入 app.db.seed：提供本模块所需的基础能力
from app.db.session import engine  # 引入 app.db.session：提供本模块所需的基础能力
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力


def ensure_default_admin() -> str: # 调用 ensure_default_admin：执行对应业务步骤
    settings = get_settings() # 调用 get_settings：执行对应业务步骤
    username = os.getenv("DEFAULT_ADMIN_USER", "admin") # 调用 getenv：执行对应业务步骤
    password = os.getenv("DEFAULT_ADMIN_PASSWORD") # 调用 getenv：执行对应业务步骤
    if not password:  # 条件判定：not password:，命中后进入对应处理分支
        if settings.env == "production":  # 条件判定：settings.env == "production":，命中后进入对应处理分支
            raise RuntimeError("生产环境必须设置 DEFAULT_ADMIN_PASSWORD")  # 抛出异常：RuntimeError("生产环境必须设置 DEFAULT_ADMIN_PASSWORD")，中止当前流程并向上层传播
        password = "Admin@12345" # 设定 password：保存当前步骤处理结果
    with engine.begin() as conn:  # 上下文管理：自动获取并释放资源
        exists = conn.execute( # 调用 execute：执行数据库语句
            text("SELECT 1 FROM users WHERE username=:u"), {"u": username} # 调用 text：执行对应业务步骤
        ).first() # 调用 first：执行对应业务步骤
        if exists:  # 条件判定：exists:，命中后进入对应处理分支
            return "exists" # 返回当前计算或渲染结果
        conn.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                "INSERT INTO users(username,display_name,password_hash,role,max_clearance,active,"  # 处理最高密级权限、角色
                "created_at,updated_at) VALUES(:u,:dn,:ph,'admin',3,1,datetime('now'),datetime('now'))"  # 处理创建时间、更新时间
            ),
            {"u": username, "dn": "系统管理员", "ph": hash_password(password)}, # 调用 hash_password：执行对应业务步骤
        )
    return "created" # 返回当前计算或渲染结果


def main() -> None: # 调用 main：执行对应业务步骤
    applied = migrate(engine) # 调用 migrate：执行对应业务步骤
    print(f"[1/3] 迁移完成: {applied or '已是最新'}") # 按业务契约完成当前步骤处理
    report = seed_all(engine) # 调用 seed_all：执行对应业务步骤
    print(f"[2/3] 种子校验: passed={report['passed']} | " # 传入或设定 对应字段：按业务契约赋值
          f"viewpoints={report['viewpoints']} views={report['views']} " # 传入 f"viewpoints 参数
          f"coverage={report['coverage']} gap三件套={report['gap_triplet_ok']} " # 传入 f"coverage 参数
          f"contracts={report['contracts']} impl={report['impl_status']}")  # 设定 f"contracts：实现状态
    if not report["passed"]:  # 条件判定：not report["passed"]:，命中后进入对应处理分支
        raise SystemExit("种子数据断言未通过，初始化中止")  # 抛出异常：SystemExit("种子数据断言未通过，初始化中止")，中止当前流程并向上层传播
    admin_state = ensure_default_admin() # 调用 ensure_default_admin：执行对应业务步骤
    print(f"[3/3] 默认管理员: {admin_state}") # 按业务契约完成当前步骤处理
    print("数据库初始化完成。") # 按业务契约完成当前步骤处理


if __name__ == "__main__":  # 条件判定：__name__ == "__main__":，命中后进入对应处理分支
    main()  # 执行调用：main()

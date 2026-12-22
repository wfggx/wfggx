"""用户仓储：只负责 users 表的数据访问。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def get_by_id(db: Session, user_id: int) -> dict | None:  # 定义 get_by_id：操作人标识
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM users WHERE id=:id AND deleted_at IS NULL"), # 传入或设定 对应字段：软删除时间
        {"id": user_id},  # 处理操作人标识
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def get_by_username(db: Session, username: str) -> dict | None: # 调用 get_by_username：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM users WHERE username=:u AND deleted_at IS NULL"), # 传入或设定 对应字段：软删除时间
        {"u": username}, # 按业务契约完成当前步骤处理
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def create( # 调用 create：创建资源或任务
    db: Session, # 字段 db，定义数据结构契约
    username: str, # 字段 username，定义数据结构契约
    display_name: str, # 字段 display_name，定义数据结构契约
    password_hash: str, # 字段 password_hash，定义数据结构契约
    role: str,  # 处理角色
    max_clearance: int,  # 处理最高密级权限
) -> dict: # 按业务契约完成当前步骤处理
    now = _now() # 调用 _now：执行对应业务步骤
    result = db.execute(  # 设定 结果：结果
        text(  # 处理text(
            "INSERT INTO users(username, display_name, password_hash, role, max_clearance, "  # 处理最高密级权限、角色
            "active, created_at, updated_at) "  # 处理创建时间、更新时间
            "VALUES (:u,:dn,:ph,:r,:mc,1,:ca,:ua)" # 调用 VALUES：执行对应业务步骤
        ),
        {"u": username, "dn": display_name, "ph": password_hash, "r": role,  # 处理角色
         "mc": max_clearance, "ca": now, "ua": now},  # 处理最高密级权限
    )
    db.flush() # 调用 flush：执行对应业务步骤
    return get_by_id(db, result.lastrowid)  # type: ignore[arg-type]


def list_users(db: Session, max_clearance: int) -> list[dict]:  # 定义 list_users：最高密级权限
    """按密级过滤：只返回 max_clearance 以内的用户（防侧信道）。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT id, username, display_name, role, max_clearance, active, created_at "  # 处理最高密级权限、创建时间、角色
            "FROM users WHERE deleted_at IS NULL AND max_clearance <= :mc ORDER BY id"  # 设定 最高密级权限、软删除时间：最高密级权限、软删除时间
        ),
        {"mc": max_clearance},  # 处理最高密级权限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def update_clearance(db: Session, user_id: int, new_clearance: int) -> None:  # 定义 update_clearance：操作人标识
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE users SET max_clearance=:mc, updated_at=:u WHERE id=:id"),  # 设定 最高密级权限：更新时间
        {"mc": new_clearance, "u": _now(), "id": user_id},  # 处理操作人标识
    )
    db.flush() # 调用 flush：执行对应业务步骤

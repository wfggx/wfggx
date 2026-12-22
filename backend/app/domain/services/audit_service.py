"""审计服务：append-only 审计写入（第七篇 §审计要求）。

覆盖登录/导入/复核/发布/密级变更/导出/权限变更。
审计表由 DDL 触发器禁止 UPDATE/DELETE。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.logging import get_logger  # 引入 app.core.logging：提供本模块所需的基础能力

logger = get_logger(__name__) # 初始化模块日志器，用于运行留痕与故障追踪


def record( # 调用 record：写入审计记录
    db: Session, # 字段 db，定义数据结构契约
    actor_id: int | None, # 字段 actor_id，定义数据结构契约
    actor_name: str, # 字段 actor_name，定义数据结构契约
    action: str,  # 处理动作要素
    resource_type: str, # 字段 resource_type，定义数据结构契约
    resource_id: str | None = None, # 接口入参 resource_id，由调用方按契约传入
    before: dict | None = None, # 接口入参 before，由调用方按契约传入
    after: dict | None = None, # 接口入参 after，由调用方按契约传入
    clearance: int | None = None,  # 设定 密级权限：密级权限
    ip: str | None = None, # 接口入参 ip，由调用方按契约传入
) -> None: # 按业务契约完成当前步骤处理
    """写一条审计日志。调用方负责事务提交。"""
    now = datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text(  # 处理text(
            "INSERT INTO audit_log(actor_id,actor_name,action,resource_type,resource_id,"  # 记录审计：审计日志表、动作要素
            "before_json,after_json,clearance,ip,created_at) "  # 处理创建时间、密级权限
            "VALUES (:aid,:an,:act,:rt,:rid,:bj,:aj,:cl,:ip,:ca)" # 调用 VALUES：执行对应业务步骤
        ),
        {
            "aid": actor_id, # 映射 aid → actor_id，用于筛选与中文展示
            "an": actor_name, # 映射 an → actor_name，用于筛选与中文展示
            "act": action,  # 处理动作要素
            "rt": resource_type, # 映射 rt → resource_type，用于筛选与中文展示
            "rid": str(resource_id) if resource_id is not None else None, # 映射 rid → str(resource_id) if resource_id is not None else None，用于筛选与中文展示
            "bj": json.dumps(before, ensure_ascii=False) if before is not None else None, # 映射 bj → json.dumps(before, ensure_ascii=False) if before is not None else None，用于筛选与中文展示
            "aj": json.dumps(after, ensure_ascii=False) if after is not None else None, # 映射 aj → json.dumps(after, ensure_ascii=False) if after is not None else None，用于筛选与中文展示
            "cl": clearance,  # 处理密级权限
            "ip": ip, # 映射 ip → ip，用于筛选与中文展示
            "ca": now, # 映射 ca → now，用于筛选与中文展示
        },
    )

"""视图仓储：dodaf_viewpoint / dodaf_view / view_display_config / view_blueprint。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def list_viewpoints(db: Session) -> list[dict]: # 调用 list_viewpoints：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM dodaf_viewpoint ORDER BY sort_order, id") # 调用 text：执行对应业务步骤
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def list_views(db: Session, viewpoint_id: int | None, coverage: str | None) -> list[dict]: # 调用 list_views：执行对应业务步骤
    where, params = "1=1", {}  # 设定 请求参数：请求参数
    if viewpoint_id:  # 条件判定：viewpoint_id:，命中后进入对应处理分支
        where += " AND viewpoint_id=:vp"; params["vp"] = viewpoint_id  # 设定 where +：请求参数
    if coverage:  # 条件判定：coverage:，命中后进入对应处理分支
        where += " AND coverage=:cv"; params["cv"] = coverage  # 设定 where +：请求参数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT * FROM dodaf_view WHERE {where} ORDER BY viewpoint_id, sort_order, id"), # 调用 text：执行对应业务步骤
        params,  # 处理请求参数
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def get_view(db: Session, code: str) -> dict | None:  # 定义 get_view：编码
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM dodaf_view WHERE code=:c"), {"c": code}  # 接收编码入参，供本步骤按该维度处理
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def view_rows(db: Session, code: str, max_clearance: int, cap: int = 60) -> list[dict]:  # 定义 view_rows：最高密级权限、编码
    """视图投影：instance_view 关联实例，密级过滤，按 cap 截断。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT i.id, i.label, i.ontology_node_id, i.layer, i.classification, "  # 处理本体节点锚点、密级、本体层级、中文字段标签映射
            "i.lifecycle_state, i.confidence "  # 处理置信度
            "FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "  # 设定 知识实例：知识实例
            "WHERE iv.view_code=:c AND i.classification <= :mc "  # 设定 DoDAF 视图码：密级
            "AND i.deleted_at IS NULL ORDER BY i.id LIMIT :cap"  # 处理软删除时间
        ),
        {"c": code, "mc": max_clearance, "cap": cap},  # 处理最高密级权限、编码
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def get_blueprint(db: Session, code: str) -> dict | None:  # 定义 get_blueprint：编码
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM view_blueprint WHERE view_code=:c"), {"c": code}  # 设定 DoDAF 视图码：编码
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def put_blueprint(db: Session, code: str, blueprint: dict, status: str = "draft") -> dict:  # 定义 put_blueprint：状态、草稿、编码
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text(  # 处理text(
            "INSERT INTO view_blueprint(view_code,blueprint_json,status,updated_at) "  # 处理更新时间、DoDAF 视图码、状态
            "VALUES(:c,:b,:s,datetime('now')) " # 调用 datetime：执行对应业务步骤
            "ON CONFLICT(view_code) DO UPDATE SET "  # 处理DoDAF 视图码
            "blueprint_json=excluded.blueprint_json, status=excluded.status, "  # 设定 "blueprint_json：状态
            "updated_at=datetime('now')"  # 设定 更新时间：更新时间
        ),
        {"c": code, "b": json.dumps(blueprint, ensure_ascii=False), "s": status},  # 设定 编码：状态
    )
    return get_blueprint(db, code)  # type: ignore[return-value]

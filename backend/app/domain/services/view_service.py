"""视图服务（M4）：视角/视图列表、视图投影（gap 三件套）、蓝图。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.infrastructure.repositories import view_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力


def viewpoints(db: Session) -> list[dict]: # 调用 viewpoints：执行对应业务步骤
    return [{ # 返回当前计算或渲染结果
        "id": r["id"], "code": r["code"],  # 处理编码
        "nameZh": r["name_zh"], "nameEn": r["name_en"], # 映射 nameZh → r["name_zh"], "nameEn": r["name_en"]，用于筛选与中文展示
    } for r in view_repo.list_viewpoints(db)] # 调用 list_viewpoints：执行对应业务步骤


def _coverage_counts(db: Session) -> tuple[dict[str, int], dict[str, int]]:  # 视图真实数据量统计
    """按视图统计真实实例数与真实关系数，供 52 视图列表直观反馈。"""
    inst = dict(db.execute(text(  # 统计每个视图的实例数
        "SELECT iv.view_code, COUNT(DISTINCT iv.instance_id) "  # 视图码与实例计数
        "FROM instance_view iv JOIN instance i ON i.id=iv.instance_id "  # 关联有效实例
        "WHERE i.deleted_at IS NULL GROUP BY iv.view_code"  # 排除软删
    )).all())  # 转为字典
    rel = dict(db.execute(text(  # 统计每个视图的真实关系数
        "SELECT iv1.view_code, COUNT(DISTINCT r.id) "  # 视图码与关系计数
        "FROM instance_relation r "  # 真实实例关系表
        "JOIN instance_view iv1 ON iv1.instance_id=r.source_id "  # 源实例视图
        "JOIN instance_view iv2 ON iv2.instance_id=r.target_id AND iv2.view_code=iv1.view_code "  # 目标实例同视图
        "GROUP BY iv1.view_code"  # 按视图分组
    )).all())  # 转为字典
    return inst, rel  # 返回两类统计


def views(db: Session, viewpoint_id: int | None, coverage: str | None) -> list[dict]: # 调用 views：执行对应业务步骤
    ic, rc = _coverage_counts(db)  # 取得真实实例与关系计数
    # AV-1 投影为全库真实统计口径，列表计数同步采用全库真实数，避免显示为 0 造成误导
    all_instances = int(db.execute(text(
        "SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL"
    )).scalar_one())  # 全库实例总数
    all_relations = int(db.execute(text("SELECT COUNT(*) FROM instance_relation")).scalar_one())  # 全库关系总数
    return [{ # 返回当前计算或渲染结果
        "code": r["code"], "viewpointId": r["viewpoint_id"],  # 处理编码
        "nameZh": r["name_zh"], "definition": r["definition"],  # 处理权威定义
        "questionZh": r["question_zh"], "coverage": r["coverage"], # 映射 questionZh → r["question_zh"], "coverage": r["coverage"]，用于筛选与中文展示
        "coverageLabel": r["coverage_label"], "kind": r["kind"], # 映射 coverageLabel → r["coverage_label"], "kind": r["kind"]，用于筛选与中文展示
        "whyGap": r.get("why_gap"), "needSource": r.get("need_source"), # 映射 whyGap → r.get("why_gap"), "needSource": r.get("need_source")，用于筛选与中文展示
        "related": r.get("related"), # 映射 related → r.get("related")，用于筛选与中文展示
        "instanceCount": all_instances if r["code"] == "AV-1" else int(ic.get(r["code"], 0)),  # 真实实例数
        "relationCount": all_relations if r["code"] == "AV-1" else int(rc.get(r["code"], 0)),  # 真实关系数
    } for r in view_repo.list_views(db, viewpoint_id, coverage)] # 调用 list_views：执行对应业务步骤


def view_rows(db: Session, code: str, max_clearance: int) -> dict:  # 定义 view_rows：最高密级权限、编码
    """视图投影；gap 视图返回空 rows + 三件套说明。"""
    view = view_repo.get_view(db, code)  # 设定 视图：编码
    if not view:  # 条件判定：视图，命中后进入对应处理分支
        raise NotFoundError("视图不存在")  # 抛出异常：NotFoundError("视图不存在")，中止当前流程并向上层传播
    cap = view.get("cap") or 60  # 设定 cap：视图
    rows = view_repo.view_rows(db, code, max_clearance, cap)  # 设定 rows：最高密级权限、编码
    gap_notice = None # 设定 gap_notice：保存当前步骤处理结果
    if view["coverage"] == "gap":  # 条件判定：视图，命中后进入对应处理分支
        gap_notice = { # 设定 gap_notice：保存当前步骤处理结果
            "whyGap": view.get("why_gap") or "",  # 处理视图
            "needSource": view.get("need_source") or "",  # 处理视图
            "related": view.get("related") or "",  # 处理视图
        }
        rows = []  # gap 视图无数据投影
    return { # 返回当前计算或渲染结果
        "viewCode": code,  # 处理编码
        "coverage": view["coverage"],  # 处理视图
        "rows": [{ # 映射 rows → [{，用于筛选与中文展示
            "id": r["id"], "label": r["label"],  # 处理中文字段标签映射
            "ontologyNodeId": r["ontology_node_id"], "layer": r["layer"],  # 处理本体节点锚点、本体层级
            "classification": r["classification"],  # 处理密级
            "lifecycleState": r["lifecycle_state"], "confidence": r["confidence"],  # 处理置信度
        } for r in rows], # 按业务契约完成当前步骤处理
        "gapNotice": gap_notice, # 映射 gapNotice → gap_notice，用于筛选与中文展示
    }


def get_blueprint(db: Session, code: str) -> dict:  # 定义 get_blueprint：编码
    view = view_repo.get_view(db, code)  # 设定 视图：编码
    if not view:  # 条件判定：视图，命中后进入对应处理分支
        raise NotFoundError("视图不存在")  # 抛出异常：NotFoundError("视图不存在")，中止当前流程并向上层传播
    row = view_repo.get_blueprint(db, code)  # 设定 row：编码
    return { # 返回当前计算或渲染结果
        "viewCode": code,  # 处理编码
        "blueprint": json.loads(row["blueprint_json"]) if row else {}, # 映射 blueprint → json.loads(row["blueprint_json"]) if row else {}，用于筛选与中文展示
        "status": row["status"] if row else "draft",  # 处理状态、草稿
    }


def put_blueprint(db: Session, code: str, blueprint: dict, status: str) -> dict:  # 定义 put_blueprint：状态、编码
    view = view_repo.get_view(db, code)  # 设定 视图：编码
    if not view:  # 条件判定：视图，命中后进入对应处理分支
        raise NotFoundError("视图不存在")  # 抛出异常：NotFoundError("视图不存在")，中止当前流程并向上层传播
    row = view_repo.put_blueprint(db, code, blueprint, status)  # 设定 row：状态、编码
    return { # 返回当前计算或渲染结果
        "viewCode": code,  # 处理编码
        "blueprint": json.loads(row["blueprint_json"]), # 映射 blueprint → json.loads(row["blueprint_json"])，用于筛选与中文展示
        "status": row["status"],  # 处理状态
    }

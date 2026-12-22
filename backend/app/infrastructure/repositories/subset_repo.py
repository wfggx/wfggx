"""裁剪仓储：knowledge_subset 12 项 manifest 生成/落库/查询。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

# manifest 12 列（顺序与 S10 对齐）
MANIFEST_COLUMNS = [
    "manifest_ontology_json", "manifest_instances_json", "manifest_views_json", # 按业务契约完成当前步骤处理
    "manifest_terms_json", "manifest_evidence_json", "manifest_versions_json", # 按业务契约完成当前步骤处理
    "manifest_conditions_json", "manifest_classification_json", # 按业务契约完成当前步骤处理
    "manifest_consistency_json", "manifest_changelog_json", # 按业务契约完成当前步骤处理
    "manifest_queries_json", "manifest_visual_json", # 按业务契约完成当前步骤处理
]
# 与列一一对应的 12 个逻辑键（S10 / SubsetManifest）
MANIFEST_KEYS = [
    "ontology", "instances", "views", "terms", "evidenceIndex", "versions", # 按业务契约完成当前步骤处理
    "conditions", "classification", "consistencyReport", "changelog",  # 处理密级
    "queryTemplates", "visualConfig", # 按业务契约完成当前步骤处理
]


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def _j(value: Any) -> str: # 调用 _j：执行对应业务步骤
    return json.dumps(value, ensure_ascii=False) # 调用 dumps：将对象序列化为 JSON


def create(db: Session, *, name: str, owner_id: int, filters: dict,  # 定义 create：名称
           manifest: dict[str, Any], classification: int, publish: bool) -> dict:  # 处理密级
    """生成裁剪包。publish=true 时要求 12 项齐全，否则抛 ContractViolationError。"""
    from app.core.errors import ContractViolationError  # 引入 app.core.errors：提供本模块所需的基础能力

    cols = {c: _j(manifest.get(k)) for c, k in zip(MANIFEST_COLUMNS, MANIFEST_KEYS)} # 调用 zip：执行对应业务步骤
    # S10：12 项齐全 = 每列有值（非 NULL）；空数组/空对象是合法的"该项为空"，不算缺项
    filled = sum(1 for c in MANIFEST_COLUMNS if cols[c] != "null")
    if publish and filled < 12:  # 条件判定：publish and filled < 12:，命中后进入对应处理分支
        missing = [c for c in MANIFEST_COLUMNS if cols[c] == "null"] # 设定 missing：保存当前步骤处理结果
        raise ContractViolationError(  # 抛出异常：ContractViolationError(，中止当前流程并向上层传播
            "裁剪包 12 项 manifest 未齐全，禁止发布", # 按业务契约完成当前步骤处理
            violations=[{  # 设定 校核违规项：校核违规项
                "rule": "S10", "severity": "error", "target_id": "",  # 处理关系终点、规则通道
                "message_zh": f"缺少 {len(missing)} 项: {', '.join(missing)}", # 映射 message_zh → f"缺少 {len(missing)} 项: {', '.join(missing)}，用于筛选与中文展示
            }],
        )
    status = "published" if publish and filled == 12 else "draft"  # 设定 状态：草稿
    published_at = _now() if status == "published" else None  # 设定 published_at：状态
    placeholders = ", ".join(f":{c}" for c in MANIFEST_COLUMNS) # 调用 join：执行对应业务步骤
    col_list = ", ".join(MANIFEST_COLUMNS) # 调用 join：执行对应业务步骤
    sql = (  # 设定 sql：sql = (
        "INSERT INTO knowledge_subset(name,owner_id,filters_json,scope,classification,"  # 处理密级、名称
        f"{col_list},status,published_at,created_at,updated_at) "  # 处理创建时间、更新时间、状态
        f"VALUES(:name,:owner,:filters,'local_view',:cl,{placeholders},:status,:pa,:ca,:ua)"  # 处理状态、名称
    )
    params = {  # 设定 请求参数：请求参数
        "name": name, "owner": owner_id, "filters": _j(filters), "cl": classification,  # 处理密级、名称
        **cols, "status": status, "pa": published_at, "ca": _now(), "ua": _now(),  # 处理状态
    }
    r = db.execute(text(sql), params)  # 设定 r：请求参数
    return get(db, r.lastrowid)  # type: ignore[arg-type]


def get(db: Session, sid: int) -> dict | None: # 调用 get：按键读取字段值
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM knowledge_subset WHERE id=:i"), {"i": sid} # 调用 text：执行对应业务步骤
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def _completeness(row: dict) -> int: # 调用 _completeness：执行对应业务步骤
    return sum(1 for c in MANIFEST_COLUMNS if row.get(c) not in (None, "", "null")) # 调用 in：执行对应业务步骤


def to_dto(row: dict) -> dict: # 调用 to_dto：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "id": row["id"], "name": row["name"], "status": row["status"],  # 处理状态、名称
        "classification": row["classification"],  # 处理密级
        "completeness": _completeness(row), "createdAt": row["created_at"],  # 处理创建时间
    }


def list_all(db: Session, max_clearance: int) -> list[dict]:  # 定义 list_all：最高密级权限
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM knowledge_subset WHERE classification <= :mc ORDER BY id DESC"),  # 设定 密级：密级
        {"mc": max_clearance},  # 处理最高密级权限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [to_dto(dict(r)) for r in rows] # 调用 dict：执行对应业务步骤


def manifest_of(row: dict) -> dict[str, Any]: # 调用 manifest_of：执行对应业务步骤
    """按 12 项键名还原 manifest（用于导出）。"""
    out: dict[str, Any] = {} # 接口入参 out，由调用方按契约传入
    for key, col in zip(MANIFEST_KEYS, MANIFEST_COLUMNS):  # 遍历处理：key, col in zip(MANIFEST_KEYS, MANIFEST_COLU，逐项执行下方逻辑
        raw = row.get(col) # 装配数据行字段，映射数据库列到接口契约
        if raw:  # 条件判定：raw:，命中后进入对应处理分支
            try:  # 进入异常保护块，捕获下游依赖或数据异常
                out[key] = json.loads(raw) # 调用 loads：解析 JSON 文本为对象
            except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                out[key] = raw # 传入 out[key] 参数
    return out # 返回当前计算或渲染结果


def filters_of(row: dict) -> dict: # 调用 filters_of：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return json.loads(row.get("filters_json") or "{}") # 调用 get：按键读取字段值
    except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return {} # 返回当前计算或渲染结果

"""影响分析仓储：闭包遍历 + 实例/视图关联 + 落库。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def closure_nodes(db: Session, node_id: int, depth: int) -> list[dict]: # 调用 closure_nodes：执行对应业务步骤
    """从节点出发，沿闭包取到 depth 的祖先与后代（排除重复）。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT c.descendant_id AS nid, c.depth AS d, n.code, n.label_zh AS label, n.layer "  # 处理中文标签、本体层级、中文字段标签映射、编码
            "FROM ontology_closure c JOIN ontology_node n ON n.id=c.descendant_id "  # 设定 本体节点表：本体节点表
            "WHERE c.ancestor_id=:n AND c.depth BETWEEN 0 AND :dep " # 传入或设定 对应字段：按业务契约赋值
            "UNION " # 按业务契约完成当前步骤处理
            "SELECT c.ancestor_id AS nid, c.depth AS d, n.code, n.label_zh AS label, n.layer "  # 处理中文标签、本体层级、中文字段标签映射、编码
            "FROM ontology_closure c JOIN ontology_node n ON n.id=c.ancestor_id "  # 设定 本体节点表：本体节点表
            "WHERE c.descendant_id=:n AND c.depth BETWEEN 0 AND :dep" # 传入或设定 对应字段：按业务契约赋值
        ),
        {"n": node_id, "dep": depth}, # 按业务契约完成当前步骤处理
    ).mappings().all() # 调用 all：执行对应业务步骤
    seen: dict[int, dict] = {} # 接口入参 seen，由调用方按契约传入
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        rec = dict(r) # 调用 dict：执行对应业务步骤
        if rec["nid"] not in seen:  # 条件判定：rec["nid"] not in seen:，命中后进入对应处理分支
            rec["direction"] = "self" if rec["d"] == 0 else "related" # 传入或设定 对应字段：按业务契约赋值
            seen[rec["nid"]] = rec # 传入或设定 对应字段：按业务契约赋值
    return list(seen.values()) # 调用 values：执行对应业务步骤


def instances_for_nodes(db: Session, node_ids: list[int], max_clearance: int) -> list[dict]:  # 定义 instances_for_nodes：最高密级权限
    if not node_ids:  # 条件判定：not node_ids:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    ph = ",".join(f":n{i}" for i in range(len(node_ids))) # 调用 len：获取集合长度
    params = {f"n{i}": n for i, n in enumerate(node_ids)}  # 设定 请求参数：请求参数
    params["mc"] = max_clearance  # 设定 请求参数：最高密级权限
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            f"SELECT DISTINCT i.id, i.label, i.classification FROM instance i "  # 处理密级、知识实例、中文字段标签映射
            f"LEFT JOIN instance_node_link il ON il.instance_id=i.id " # 传入或设定 对应字段：按业务契约赋值
            f"WHERE (i.ontology_node_id IN ({ph}) OR il.ontology_node_id IN ({ph})) "  # 处理本体节点锚点
            f"AND i.classification <= :mc AND i.deleted_at IS NULL ORDER BY i.id"  # 设定 密级：软删除时间
        ),
        {**params, **{f"n{i}": n for i, n in enumerate(node_ids)}},  # 处理请求参数
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def views_for_instances(db: Session, instance_ids: list[int]) -> list[str]: # 调用 views_for_instances：执行对应业务步骤
    if not instance_ids:  # 条件判定：not instance_ids:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    ph = ",".join(f":i{i}" for i in range(len(instance_ids))) # 调用 len：获取集合长度
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT DISTINCT view_code FROM instance_view WHERE instance_id IN ({ph}) ORDER BY view_code"),  # 处理DoDAF 视图码
        {f"i{i}": v for i, v in enumerate(instance_ids)}, # 调用 enumerate：带序号遍历集合
    ).scalars().all() # 调用 all：执行对应业务步骤
    return list(rows) # 调用 list：执行对应业务步骤


def edges_for_nodes(db: Session, node_ids: list[int]) -> list[dict]: # 调用 edges_for_nodes：执行对应业务步骤
    if not node_ids:  # 条件判定：not node_ids:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    ph = ",".join(f":n{i}" for i in range(len(node_ids))) # 调用 len：获取集合长度
    params = {f"n{i}": n for i, n in enumerate(node_ids)}  # 设定 请求参数：请求参数
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            f"SELECT source_id, target_id, relation_code, impl_status FROM ontology_edge "  # 处理本体边表、实现状态、关系起点、关系终点
            f"WHERE source_id IN ({ph}) AND target_id IN ({ph})"  # 处理关系起点、关系终点
        ),
        {**params, **{f"n{i}": n for i, n in enumerate(node_ids)}},  # 处理请求参数
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows] # 调用 dict：执行对应业务步骤


def get_instance(db: Session, iid: int) -> dict | None: # 调用 get_instance：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM instance WHERE id=:i AND deleted_at IS NULL"), {"i": iid}  # 设定 知识实例：软删除时间
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def get_view_id(db: Session, vid: int) -> dict | None: # 调用 get_view_id：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM dodaf_view WHERE id=:i"), {"i": vid} # 调用 text：执行对应业务步骤
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def instance_nodes(db: Session, iid: int) -> list[int]: # 调用 instance_nodes：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT ontology_node_id FROM instance_node_link WHERE instance_id=:i"), {"i": iid}  # 设定 本体节点锚点：本体节点锚点
    ).scalars().all() # 调用 all：执行对应业务步骤
    inst = get_instance(db, iid) # 调用 get_instance：执行对应业务步骤
    ids = set(rows) # 调用 set：设定字段值
    if inst:  # 条件判定：inst:，命中后进入对应处理分支
        ids.add(inst["ontology_node_id"])  # 执行调用：本体节点锚点
    return [x for x in ids if x] # 返回当前计算或渲染结果


def save(db: Session, *, target_type: str, target_id: int, depth: int,  # 定义 save：关系终点
         result: dict, created_by: int | None) -> int:  # 处理结果
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO impact_analysis(target_type,target_id,depth,result_json,created_by,created_at) "  # 处理创建时间、关系终点
            "VALUES(:t,:tid,:d,:r,:cb,:ca)" # 调用 VALUES：执行对应业务步骤
        ),
        {"t": target_type, "tid": target_id, "d": depth,  # 处理关系终点
         "r": json.dumps(result, ensure_ascii=False), "cb": created_by, "ca": _now()},  # 设定 结果：结果
    )
    aid = r.lastrowid # 设定 aid：保存当前步骤处理结果
    for iid in result.get("affectedInstanceIds", []):  # 遍历处理：结果，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO impact_instance(analysis_id,instance_id) VALUES(:a,:i)"), # 调用 VALUES：执行对应业务步骤
            {"a": aid, "i": iid}, # 按业务契约完成当前步骤处理
        )
    for vc in result.get("affectedViews", []):  # 遍历处理：结果，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR IGNORE INTO impact_view(analysis_id,view_code) VALUES(:a,:v)"),  # 处理DoDAF 视图码
            {"a": aid, "v": vc}, # 按业务契约完成当前步骤处理
        )
    return int(aid) # 调用 int：转换为整数


def get(db: Session, aid: int) -> dict | None: # 调用 get：按键读取字段值
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM impact_analysis WHERE id=:i"), {"i": aid} # 调用 text：执行对应业务步骤
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤

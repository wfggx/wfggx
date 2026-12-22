"""视图人工编辑仓储：投影之上的修订层（不改源数据）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def load(db: Session, view_code: str) -> dict:  # 定义 load：DoDAF 视图码
    nodes = db.execute( # 调用 execute：执行数据库语句
        text("SELECT node_id, label, kind, group_name, x, y, deleted, size, color "  # 处理中文字段标签映射
             "FROM view_node_edit WHERE view_code=:c ORDER BY id"),  # 设定 DoDAF 视图码：DoDAF 视图码
        {"c": view_code},  # 处理DoDAF 视图码
    ).mappings().all() # 调用 all：执行对应业务步骤
    edges = db.execute( # 调用 execute：执行数据库语句
        text("SELECT source, target, relation, deleted "  # 处理关系
             "FROM view_edge_edit WHERE view_code=:c ORDER BY id"),  # 设定 DoDAF 视图码：DoDAF 视图码
        {"c": view_code},  # 处理DoDAF 视图码
    ).mappings().all() # 调用 all：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "nodes": [{ # 映射 nodes → [{，用于筛选与中文展示
            "nodeId": r["node_id"], "label": r["label"], "kind": r["kind"],  # 处理中文字段标签映射
            "group": r["group_name"], "x": r["x"], "y": r["y"], # 映射 group → r["group_name"], "x": r["x"], "y": r["y"]，用于筛选与中文展示
            "deleted": bool(r["deleted"]), # 映射 deleted → bool(r["deleted"])，用于筛选与中文展示
            "size": r["size"], "color": r["color"], # 映射 size → r["size"], "color": r["color"]，用于筛选与中文展示
        } for r in nodes], # 按业务契约完成当前步骤处理
        "edges": [{ # 映射 edges → [{，用于筛选与中文展示
            "source": r["source"], "target": r["target"], # 映射 source → r["source"], "target": r["target"]，用于筛选与中文展示
            "relation": r["relation"], "deleted": bool(r["deleted"]),  # 处理关系
        } for r in edges], # 按业务契约完成当前步骤处理
    }


def save(db: Session, view_code: str, nodes: list[dict], edges: list[dict],  # 定义 save：DoDAF 视图码
         user_id: int) -> dict:  # 处理操作人标识
    now = _now() # 调用 _now：执行对应业务步骤
    for n in nodes:  # 遍历处理：n in nodes:，逐项执行下方逻辑
        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "INSERT INTO view_node_edit(view_code,node_id,label,kind,group_name,x,y,deleted,size,color,updated_by,updated_at) "  # 处理更新时间、DoDAF 视图码、中文字段标签映射
            "VALUES(:c,:n,:l,:k,:g,:x,:y,:d,:sz,:co,:u,:t) " # 调用 VALUES：执行对应业务步骤
            "ON CONFLICT(view_code,node_id) DO UPDATE SET "  # 处理DoDAF 视图码
            "label=excluded.label, kind=excluded.kind, group_name=excluded.group_name, "  # 接收中文字段标签映射入参，供本步骤按该维度处理
            "x=excluded.x, y=excluded.y, deleted=excluded.deleted, " # 传入 "x 参数
            "size=excluded.size, color=excluded.color, " # 传入 "size 参数
            "updated_by=excluded.updated_by, updated_at=excluded.updated_at"  # 设定 "updated_by：更新时间
        ), {
            "c": view_code, "n": n["nodeId"], "l": n.get("label"),  # 处理DoDAF 视图码、中文字段标签映射
            "k": n.get("kind"), "g": n.get("group"), # 映射 k → n.get("kind"), "g": n.get("group")，用于筛选与中文展示
            "x": float(n["x"]), "y": float(n["y"]), # 映射 x → float(n["x"]), "y": float(n["y"])，用于筛选与中文展示
            "d": 1 if n.get("deleted") else 0, "u": user_id, "t": now,  # 处理操作人标识
            "sz": (float(n["size"]) if n.get("size") is not None else None), # 映射 sz → (float(n["size"]) if n.get("size") is not None else None)，用于筛选与中文展示
            "co": n.get("color"), # 映射 co → n.get("color")，用于筛选与中文展示
        })
    for e in edges:  # 遍历处理：e in edges:，逐项执行下方逻辑
        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "INSERT INTO view_edge_edit(view_code,source,target,relation,deleted,created_by,created_at) "  # 处理创建时间、DoDAF 视图码、关系
            "VALUES(:c,:s,:t,:r,:d,:u,:ts) " # 调用 VALUES：执行对应业务步骤
            "ON CONFLICT(view_code,source,target,relation) DO UPDATE SET "  # 处理DoDAF 视图码、关系
            "deleted=excluded.deleted, created_by=excluded.created_by, created_at=excluded.created_at"  # 设定 "deleted：创建时间
        ), {
            "c": view_code, "s": e["source"], "t": e["target"],  # 处理DoDAF 视图码
            "r": e.get("relation") or "manual",  # 处理关系
            "d": 1 if e.get("deleted") else 0, "u": user_id, "ts": now,  # 处理操作人标识
        })
    return load(db, view_code)  # 返回DoDAF 视图码，作为本步骤输出


def reset(db: Session, view_code: str) -> None:  # 定义 reset：DoDAF 视图码
    db.execute(text("DELETE FROM view_node_edit WHERE view_code=:c"), {"c": view_code})  # 写入数据库：DoDAF 视图码
    db.execute(text("DELETE FROM view_edge_edit WHERE view_code=:c"), {"c": view_code})  # 写入数据库：DoDAF 视图码

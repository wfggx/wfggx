"""视图节点 → 知识库对象绑定仓储。

有主键节点（i<N>/i:<N>/o:<N>/t:<N>）由 ID 规则直接解析；
无主键节点（row:/col:/n/manual:/cell: 等）通过 view_node_binding 表绑定。
该映射让「在视图里改节点 = 改实例数据本体」成为可能。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

_INST_VIEW_RE = re.compile(r"^i(\d+)$") # 定义模块级常量 _INST_VIEW_RE，约束处理边界
_INST_GRAPH_RE = re.compile(r"^i:(\d+)$") # 定义模块级常量 _INST_GRAPH_RE，约束处理边界
_ONTO_RE = re.compile(r"^o:(\d+)$") # 定义模块级常量 _ONTO_RE，约束处理边界
_TERM_RE = re.compile(r"^t:(\d+)$") # 定义模块级常量 _TERM_RE，约束处理边界


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def parse_intrinsic(node_id: str) -> tuple[str, int] | None: # 调用 parse_intrinsic：执行对应业务步骤
    """按 ID 规则解析内建绑定（无需映射表）。返回 (object_type, object_id)。"""
    for pattern, kind in ((_INST_VIEW_RE, "instance"), (_INST_GRAPH_RE, "instance"),  # 遍历处理：知识实例，逐项执行下方逻辑
                          (_ONTO_RE, "ontology"), (_TERM_RE, "term")):  # 处理运行术语库
        m = pattern.match(node_id) # 调用 match：执行对应业务步骤
        if m:  # 条件判定：m:，命中后进入对应处理分支
            return kind, int(m.group(1)) # 调用 group：执行对应业务步骤
    return None # 返回当前计算或渲染结果


def resolve(db: Session, view_code: str, node_id: str) -> dict | None:  # 定义 resolve：DoDAF 视图码
    """解析节点绑定的知识库对象。优先内建 ID 规则，其次查绑定表。"""
    intrinsic = parse_intrinsic(node_id) # 调用 parse_intrinsic：执行对应业务步骤
    if intrinsic:  # 条件判定：intrinsic:，命中后进入对应处理分支
        return {"nodeId": node_id, "objectType": intrinsic[0], "objectId": intrinsic[1], # 返回当前计算或渲染结果
                "source": "intrinsic", "objectLabel": None} # 映射 source → intrinsic", "objectLabel": None，用于筛选与中文展示
    row = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT object_type, object_id, object_label FROM view_node_binding " # 按业务契约完成当前步骤处理
        "WHERE view_code=:c AND node_id=:n"  # 设定 DoDAF 视图码：DoDAF 视图码
    ), {"c": view_code, "n": node_id}).mappings().first()  # 执行调用：DoDAF 视图码
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    return {"nodeId": node_id, "objectType": row["object_type"], "objectId": row["object_id"], # 返回当前计算或渲染结果
            "source": "binding", "objectLabel": row["object_label"]} # 映射 source → binding", "objectLabel": row["object_label"]，用于筛选与中文展示


def resolve_many(db: Session, view_code: str, node_ids: list[str]) -> dict[str, dict]:  # 定义 resolve_many：DoDAF 视图码
    """批量解析节点绑定。"""
    out: dict[str, dict] = {} # 接口入参 out，由调用方按契约传入
    for nid in set(node_ids):  # 遍历处理：nid in set(node_ids):，逐项执行下方逻辑
        r = resolve(db, view_code, nid)  # 设定 r：DoDAF 视图码
        if r:  # 条件判定：r:，命中后进入对应处理分支
            out[nid] = r # 传入 out[nid] 参数
    return out # 返回当前计算或渲染结果


def load(db: Session, view_code: str) -> list[dict]:  # 定义 load：DoDAF 视图码
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT node_id, object_type, object_id, object_label FROM view_node_binding " # 按业务契约完成当前步骤处理
        "WHERE view_code=:c ORDER BY id"  # 设定 DoDAF 视图码：DoDAF 视图码
    ), {"c": view_code}).mappings().all()  # 执行调用：DoDAF 视图码
    return [{"nodeId": r["node_id"], "objectType": r["object_type"], # 返回当前计算或渲染结果
             "objectId": r["object_id"], "objectLabel": r["object_label"]} for r in rows] # 映射 objectId → r["object_id"], "objectLabel": r["object_label"]} for r in rows]，用于筛选与中文展示


def bind(db: Session, view_code: str, node_id: str, object_type: str, object_id: int,  # 定义 bind：DoDAF 视图码
         object_label: str | None, user_id: int) -> dict:  # 处理操作人标识
    now = _now() # 调用 _now：执行对应业务步骤
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "INSERT INTO view_node_binding(view_code,node_id,object_type,object_id,object_label,"  # 处理DoDAF 视图码
        "created_by,created_at,updated_at) VALUES(:c,:n,:ot,:oid,:ol,:u,:ca,:ua) "  # 处理创建时间、更新时间
        "ON CONFLICT(view_code,node_id) DO UPDATE SET "  # 处理DoDAF 视图码
        "object_type=excluded.object_type, object_id=excluded.object_id, " # 传入 "object_type 参数
        "object_label=excluded.object_label, updated_at=excluded.updated_at"  # 设定 "object_label：更新时间
    ), {"c": view_code, "n": node_id, "ot": object_type, "oid": object_id,  # 处理DoDAF 视图码
        "ol": object_label, "u": user_id, "ca": now, "ua": now})  # 处理操作人标识
    return {"nodeId": node_id, "objectType": object_type, "objectId": object_id, # 返回当前计算或渲染结果
            "objectLabel": object_label, "source": "binding"} # 映射 objectLabel → object_label, "source": "binding，用于筛选与中文展示


def unbind(db: Session, view_code: str, node_id: str) -> bool:  # 定义 unbind：DoDAF 视图码
    r = db.execute(text("DELETE FROM view_node_binding WHERE view_code=:c AND node_id=:n"),  # 设定 r：DoDAF 视图码
                   {"c": view_code, "n": node_id})  # 处理DoDAF 视图码
    return r.rowcount > 0 # 返回当前计算或渲染结果


def object_exists(db: Session, object_type: str, object_id: int) -> bool: # 调用 object_exists：执行对应业务步骤
    table = {"instance": "instance", "ontology": "ontology_node", "term": "term"}.get(object_type)  # 设定 table：本体节点表、知识实例、运行术语库
    if not table:  # 条件判定：not table:，命中后进入对应处理分支
        return False # 返回当前计算或渲染结果
    cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()} # 调用 all：执行对应业务步骤
    where = "id=:i" # 设定 where：保存当前步骤处理结果
    if "deleted_at" in cols:  # 条件判定：软删除时间，命中后进入对应处理分支
        where += " AND deleted_at IS NULL"  # 设定 where +：软删除时间
    elif "deleted" in cols:  # 条件判定：f "deleted" in cols:，命中后进入对应处理分支
        where += " AND COALESCE(deleted,0)=0" # 调用 COALESCE：执行对应业务步骤
    elif "is_deleted" in cols:  # 条件判定：f "is_deleted" in cols:，命中后进入对应处理分支
        where += " AND COALESCE(is_deleted,0)=0" # 调用 COALESCE：执行对应业务步骤
    return db.execute(text(f"SELECT 1 FROM {table} WHERE {where}"), {"i": object_id}).first() is not None # 调用 first：执行对应业务步骤


def object_label(db: Session, object_type: str, object_id: int) -> str | None: # 调用 object_label：执行对应业务步骤
    table, col = { # 传入 table, col 参数
        "instance": ("instance", "label"),  # 处理知识实例、中文字段标签映射
        "ontology": ("ontology_node", "label_zh"),  # 处理本体节点表、中文标签
        "term": ("term", "canonical"),  # 处理运行术语库
    }.get(object_type, (None, None)) # 调用 get：按键读取字段值
    if not table:  # 条件判定：not table:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    row = db.execute(text(f"SELECT {col} FROM {table} WHERE id=:i"), {"i": object_id}).first() # 调用 first：执行对应业务步骤
    return str(row[0]) if row else None # 调用 str：转换为字符串

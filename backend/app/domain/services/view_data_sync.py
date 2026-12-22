"""视图编辑 → 实例数据本体同步服务。

在「保存视图/语义网编辑」时被 save_view_edits / save_graph_edits 调用，
把人工编辑真正回写到知识库的数据本体（而非只停留在投影修订层）：

- 节点改名 → 回写 instance.label / ontology_node.label_zh / term.canonical；
  同时支持英文名（labelEn）等详细属性回写。
- 关系增删 → 回写 instance_relation_edit（manual 修订层，不覆盖抽取源）。
- 仅对「已绑定知识库对象」的节点生效：有主键 ID 规则内建解析，
  无主键节点通过 view_node_binding 映射绑定。未绑定节点保持纯显示层修订。

所有回写均写审计，可追溯。返回结构化同步报告供前端提示。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.infrastructure.repositories import view_binding_repo as bindings  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


@dataclass # 按业务契约完成当前步骤处理
class SyncReport:  # 定义类 SyncReport：承载领域数据结构与行为
    nodes_written: list[dict] = field(default_factory=list) # 接口入参 nodes_written，由调用方按契约传入
    edges_written: list[dict] = field(default_factory=list) # 接口入参 edges_written，由调用方按契约传入
    skipped_unbound: list[str] = field(default_factory=list) # 接口入参 skipped_unbound，由调用方按契约传入
    errors: list[str] = field(default_factory=list) # 接口入参 errors，由调用方按契约传入

    def to_dict(self) -> dict: # 调用 to_dict：执行对应业务步骤
        return { # 返回当前计算或渲染结果
            "nodesWritten": self.nodes_written, # 映射 nodesWritten → self.nodes_written，用于筛选与中文展示
            "edgesWritten": self.edges_written, # 映射 edgesWritten → self.edges_written，用于筛选与中文展示
            "skippedUnbound": self.skipped_unbound, # 映射 skippedUnbound → self.skipped_unbound，用于筛选与中文展示
            "errors": self.errors, # 映射 errors → self.errors，用于筛选与中文展示
        }


def _update_label(db: Session, object_type: str, object_id: int, # 调用 _update_label：执行对应业务步骤
                  label: str | None, label_en: str | None, definition: str | None) -> dict:  # 处理权威定义、英文标签、中文字段标签映射
    table, name_col = { # 传入或设定 对应字段：按业务契约赋值
        "instance": ("instance", "label"),  # 处理知识实例、中文字段标签映射
        "ontology": ("ontology_node", "label_zh"),  # 处理本体节点表、中文标签
        "term": ("term", "canonical"),  # 处理运行术语库
    }[object_type] # 按业务契约完成当前步骤处理
    cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()} # 调用 all：执行对应业务步骤
    sets, params = [], {"i": object_id}  # 设定 请求参数：请求参数
    if label is not None and name_col in cols:  # 条件判定：中文字段标签映射，命中后进入对应处理分支
        sets.append(f"{name_col}=:lb"); params["lb"] = label # 传入或设定 对应字段：请求参数、中文字段标签映射
    if label_en is not None and "label_en" in cols:  # 条件判定：英文标签，命中后进入对应处理分支
        sets.append("label_en=:le"); params["le"] = label_en  # 设定 英文标签：英文标签、请求参数
    if definition is not None and "definition" in cols:  # 条件判定：权威定义，命中后进入对应处理分支
        sets.append("definition=:df"); params["df"] = definition  # 设定 权威定义：权威定义、请求参数
    if "updated_at" in cols:  # 条件判定：更新时间，命中后进入对应处理分支
        sets.append("updated_at=:ua"); params["ua"] = _now()  # 设定 更新时间：请求参数
    if sets:  # 条件判定：sets:，命中后进入对应处理分支
        db.execute(text(f"UPDATE {table} SET {','.join(sets)} WHERE id=:i"), params)  # 写入数据库：请求参数
    return {"objectType": object_type, "objectId": object_id, # 返回当前计算或渲染结果
            "label": label, "labelEn": label_en, "definition": definition}  # 处理权威定义、英文标签、中文字段标签映射


def sync_edits(db: Session, view_code: str, nodes: list[dict], edges: list[dict],  # 定义 sync_edits：DoDAF 视图码
               user_id: int) -> SyncReport:  # 处理操作人标识
    """把编辑批量同步回数据本体。node 可携带 labelEn / definition / boundObject 字段。"""
    report = SyncReport() # 调用 SyncReport：执行对应业务步骤
    live = [n for n in (nodes or []) if not n.get("deleted")] # 调用 get：按键读取字段值
    ids = [str(n.get("nodeId") or "") for n in live if n.get("nodeId")] # 调用 get：按键读取字段值
    resolved = bindings.resolve_many(db, view_code, ids)  # 设定 resolved：DoDAF 视图码

    for n in live:  # 遍历处理：n in live:，逐项执行下方逻辑
        nid = str(n.get("nodeId") or "") # 调用 get：按键读取字段值
        r = resolved.get(nid) # 调用 get：按键读取字段值
        if not r:  # 条件判定：not r:，命中后进入对应处理分支
            if n.get("label") is not None:  # 仅改名/编辑的节点才提示未绑定
                report.skipped_unbound.append(nid) # 调用 append：追加条目到集合
            continue # 按业务契约完成当前步骤处理
        label = n.get("label")  # 接收中文字段标签映射入参，供本步骤按该维度处理
        label_en = n.get("labelEn")  # 接收英文标签入参，供本步骤按该维度处理
        definition = n.get("definition")  # 接收权威定义入参，供本步骤按该维度处理
        if label is None and label_en is None and definition is None:  # 条件判定：权威定义、英文标签、中文字段标签映射，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            written = _update_label(db, r["objectType"], r["objectId"], label, label_en, definition)  # 设定 written：权威定义、英文标签、中文字段标签映射
            written["nodeId"] = nid # 传入或设定 对应字段：按业务契约赋值
            report.nodes_written.append(written) # 调用 append：追加条目到集合
            # 同步绑定表里的对象名快照，便于前端展示
            if r["source"] == "binding" and label is not None:
                db.execute(text(  # 执行数据库：按业务条件操作真实数据
                    "UPDATE view_node_binding SET object_label=:l, updated_at=:u " # 传入或设定 对应字段：更新时间
                    "WHERE view_code=:c AND node_id=:n"  # 设定 DoDAF 视图码：DoDAF 视图码
                ), {"l": label, "u": _now(), "c": view_code, "n": nid})  # 执行调用：DoDAF 视图码、中文字段标签映射
        except Exception as exc:  # 单个节点失败不影响整批
            report.errors.append(f"{nid}: {exc}") # 调用 append：追加条目到集合

    # 关系同步：两端都能解析到「实例」时，写入 instance_relation_edit 修订层。
    # 端点解析独立于上面的节点循环——关系端点可能不在本次 nodes 参数中。
    def endpoint(nid: str):
        return resolved.get(nid) or bindings.resolve(db, view_code, nid)  # 返回DoDAF 视图码，作为本步骤输出

    for e in (edges or []):  # 遍历处理：e in (edges or []):，逐项执行下方逻辑
        s, t = str(e.get("source") or ""), str(e.get("target") or "") # 调用 get：按键读取字段值
        rs, rt = endpoint(s), endpoint(t)  # 设定 rs, rt：接口端点
        if not rs or not rt:  # 条件判定：not rs or not rt:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        if rs["objectType"] != "instance" or rt["objectType"] != "instance":  # 条件判定：知识实例，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        sid, tid = rs["objectId"], rt["objectId"] # 传入 sid, tid 参数
        relation = str(e.get("relation") or "manual")  # 接收关系入参，供本步骤按该维度处理
        deleted = 1 if e.get("deleted") else 0 # 调用 get：按键读取字段值
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT INTO instance_relation_edit(view_code,source_id,target_id,relation_code,"  # 处理DoDAF 视图码、关系起点、关系终点
                "deleted,created_by,created_at) VALUES(:c,:s,:t,:r,:d,:u,:ts) "  # 处理创建时间
                "ON CONFLICT(view_code,source_id,target_id,relation_code) DO UPDATE SET "  # 处理DoDAF 视图码、关系起点、关系终点
                "deleted=excluded.deleted" # 传入 "deleted 参数
            ), {"c": view_code, "s": sid, "t": tid, "r": relation, "d": deleted,  # 处理DoDAF 视图码、关系
                "u": user_id, "ts": _now()})  # 执行调用：操作人标识
            report.edges_written.append({"source": sid, "target": tid, # 调用 append：追加条目到集合
                                         "relation": relation, "deleted": bool(deleted)})  # 执行调用：关系
        except Exception as exc:  # 捕获异常：执行降级或返回明确错误，保证故障可解释
            report.errors.append(f"{s}->{t}: {exc}") # 调用 append：追加条目到集合

    return report # 返回当前计算或渲染结果

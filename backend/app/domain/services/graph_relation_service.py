"""实例间语义关系推断（精准度底座：修复图谱稀疏）。

基线：526 个实例仅靠 instance→ontology 星型连接，无实例间横向关系。
本服务基于可追溯的共现证据保守推断实例间关系：
  - CO_PARAGRAPH：同段落证据命中（强信号）
  - SAME_TASK：同任务域（中信号）
  - SAME_ONTOLOGY：同本体族（弱信号，仅作补充）

幂等：UNIQUE(source,target,relation) + 先清后建的 source_ref 标记。
限制：每个实例最多保留 TOP_K 条，避免共现导致完全图爆炸。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from collections import defaultdict  # 引入 collections：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.domain.services import audit_service  # 引入 app.domain.services：审计服务

TOP_K = 6 # 定义模块级常量 TOP_K，约束处理边界
MIN_CONFIDENCE = 0.45 # 定义模块级常量 MIN_CONFIDENCE，约束处理边界


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def _pair(a: int, b: int) -> tuple[int, int]: # 调用 _pair：执行对应业务步骤
    return (a, b) if a < b else (b, a) # 调用 else：执行对应业务步骤


def rebuild_instance_relations(db: Session, *, user_id: int, user_name: str) -> dict:  # 定义 rebuild_instance_relations：操作人名称、操作人标识
    """重建实例间关系表（先按 source_ref 清空推断边，再按证据重算）。"""
    now = _now() # 调用 _now：执行对应业务步骤
    # 幂等：只清理由本服务推断的边（source_ref 标记）
    db.execute(text("DELETE FROM instance_relation WHERE source_ref LIKE 'infer:%'"))

    candidates: dict[tuple[int, int], dict] = {} # 接口入参 candidates，由调用方按契约传入

    def add(a: int, b: int, code: str, ref: str, conf: float) -> None:  # 定义 add：编码
        if a == b:  # 条件判定：a == b:，命中后进入对应处理分支
            return  # 处理return
        pair = _pair(a, b) # 调用 _pair：执行对应业务步骤
        # 取最高置信的关系
        prev = candidates.get(pair)
        if prev and prev["confidence"] >= conf:  # 条件判定：置信度，命中后进入对应处理分支
            return  # 处理return
        candidates[pair] = { # 传入或设定 对应字段：按业务契约赋值
            "source_id": pair[0], "target_id": pair[1],  # 处理关系起点、关系终点
            "relation_code": code, "source_ref": ref, "confidence": conf,  # 处理置信度、编码
        }

    # 1) 同段落共现（强信号）：evidence 表里同 paragraph_id 的多个实例
    para_inst: dict[int, set[int]] = defaultdict(set)
    for r in db.execute(text(  # 遍历处理：r in db.execute(text(，逐项执行下方逻辑
        "SELECT paragraph_id, instance_id FROM evidence "  # 处理证据锚点
        "WHERE instance_id IS NOT NULL AND paragraph_id IS NOT NULL" # 按业务契约完成当前步骤处理
    )).all(): # 调用 all：执行对应业务步骤
        para_inst[int(r[0])].add(int(r[1])) # 调用 int：转换为整数
    for para, insts in para_inst.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        members = sorted(insts) # 调用 sorted：执行对应业务步骤
        for i, a in enumerate(members):  # 遍历处理：i, a in enumerate(members):，逐项执行下方逻辑
            for b in members[i + 1:]:  # 遍历处理：b in members[i + 1:]:，逐项执行下方逻辑
                add(a, b, "CO_PARAGRAPH", f"infer:para:{para}", 0.75) # 调用 add：执行对应业务步骤

    # 2) 同任务域（中信号）
    task_inst: dict[str, set[int]] = defaultdict(set)
    for r in db.execute(text("SELECT task_code, instance_id FROM instance_task")).all():  # 遍历处理：ART 任务码，逐项执行下方逻辑
        task_inst[str(r[0])].add(int(r[1])) # 调用 int：转换为整数
    for code, insts in task_inst.items():  # 遍历处理：数据条目、编码，逐项执行下方逻辑
        members = sorted(insts) # 调用 sorted：执行对应业务步骤
        for i, a in enumerate(members):  # 遍历处理：i, a in enumerate(members):，逐项执行下方逻辑
            for b in members[i + 1:]:  # 遍历处理：b in members[i + 1:]:，逐项执行下方逻辑
                add(a, b, "SAME_TASK", f"infer:task:{code}", 0.6)  # 执行调用：编码、任务要素

    # 3) 同本体族（弱信号）
    onto_inst: dict[int, set[int]] = defaultdict(set)
    for r in db.execute(text(  # 遍历处理：r in db.execute(text(，逐项执行下方逻辑
        "SELECT ontology_node_id, instance_id FROM instance_node_link WHERE ontology_node_id IS NOT NULL"  # 处理本体节点锚点
    )).all(): # 调用 all：执行对应业务步骤
        onto_inst[int(r[0])].add(int(r[1])) # 调用 int：转换为整数
    for nid, insts in onto_inst.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        members = sorted(insts) # 调用 sorted：执行对应业务步骤
        for i, a in enumerate(members):  # 遍历处理：i, a in enumerate(members):，逐项执行下方逻辑
            for b in members[i + 1:]:  # 遍历处理：b in members[i + 1:]:，逐项执行下方逻辑
                add(a, b, "SAME_ONTOLOGY", f"infer:onto:{nid}", 0.5) # 调用 add：执行对应业务步骤

    # TOP_K 裁剪：按置信度排序，每个实例最多保留 TOP_K 条
    degree: dict[int, int] = defaultdict(int)
    ordered = sorted(candidates.values(), key=lambda x: -x["confidence"])  # 设定 ordered：置信度
    kept = [] # 设定 kept：保存当前步骤处理结果
    for c in ordered:  # 遍历处理：c in ordered:，逐项执行下方逻辑
        a, b = c["source_id"], c["target_id"]  # 设定 a, b：关系起点、关系终点
        if degree[a] >= TOP_K or degree[b] >= TOP_K:  # 条件判定：degree[a] >= TOP_K or degree[b] >= TOP_K:，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        degree[a] += 1 # 传入 degree[a] + 参数
        degree[b] += 1 # 传入 degree[b] + 参数
        kept.append(c) # 调用 append：追加条目到集合

    for c in kept:  # 遍历处理：c in kept:，逐项执行下方逻辑
        db.execute(  # 执行数据库：按业务条件操作真实数据
            text("INSERT OR REPLACE INTO instance_relation(source_id,target_id,relation_code,"  # 处理实例关系表、关系起点、关系终点
                 "source_ref,confidence,created_at) "  # 处理置信度、创建时间
                 "VALUES(:source_id,:target_id,:relation_code,:source_ref,:confidence,:ca)"),  # 处理置信度、关系起点、关系终点
            {**c, "ca": now}, # 按业务契约完成当前步骤处理
        )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    result = {  # 设定 结果：结果
        "pairs_candidates": len(candidates), # 映射 pairs_candidates → len(candidates)，用于筛选与中文展示
        "edges_kept": len(kept), # 映射 edges_kept → len(kept)，用于筛选与中文展示
        "instances_touched": len(degree), # 映射 instances_touched → len(degree)，用于筛选与中文展示
        "top_k": TOP_K, # 映射 top_k → TOP_K，用于筛选与中文展示
    }
    audit_service.record(db, user_id, user_name, "graph_rebuild_instance_relations", "instance_relation",  # 记录审计：实例关系表、审计服务、操作人名称、操作人标识
                         after=result)  # 设定 after：结果
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return result  # 返回结果，作为本步骤输出

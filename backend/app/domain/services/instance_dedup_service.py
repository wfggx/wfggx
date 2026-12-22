"""全要素整合后的重复/冲突检测与人工消解。

规则：
- 归一化中文主名/英文名后相同：同本体 → duplicate，异本体 → conflict。
- 同本体但名称不同、证据重叠 ≥2 段 → duplicate（疑似同一事实的不同表述）。
- 候选进入 instance_duplicate_candidate，人工 merge / dismiss / resolve。
- merge 仅用于 duplicate：保留 id 较小者，迁移证据/视图/域/任务/本体链接/人工关系绑定，
  软删重复实例并写审计；conflict 不自动合并，只能 resolve/dismiss。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import re  # 引入 re：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, ConflictError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain.services import audit_service  # 引入 app.domain.services：审计服务


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def _norm(value: str | None) -> str: # 调用 _norm：执行对应业务步骤
    return re.sub(r"[\s\W_]+", "", (value or "").strip().lower()) # 调用 lower：执行对应业务步骤


def _overlap(db: Session, a: int, b: int) -> int: # 调用 _overlap：执行对应业务步骤
    row = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT COUNT(*) FROM (SELECT evidence_id FROM instance_evidence " # 调用 FROM：执行对应业务步骤
        "WHERE instance_id IN (:a,:b) GROUP BY evidence_id HAVING COUNT(*)=2)" # 调用 COUNT：执行对应业务步骤
    ), {"a": a, "b": b}).scalar_one() # 调用 scalar_one：执行对应业务步骤
    return int(row) # 调用 int：转换为整数


def scan(db: Session, *, max_clearance: int, user_id: int) -> dict:  # 定义 scan：最高密级权限、操作人标识
    """扫描当前可见实例，生成/更新重复与冲突候选。"""
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT id, label, label_en, ontology_node_id FROM instance "  # 处理本体节点锚点、知识实例、英文标签、中文字段标签映射
        "WHERE deleted_at IS NULL AND classification<=:mc"  # 设定 密级、软删除时间：密级、软删除时间
    ), {"mc": max_clearance}).mappings().all()  # 执行调用：最高密级权限
    instances = [dict(r) for r in rows] # 调用 dict：执行对应业务步骤
    created = 0 # 设定 created：保存当前步骤处理结果
    # 清理上一轮扫描产生的无证据重叠噪声候选（如“目标/战斗力”等泛化标签）
    db.execute(text(
        "DELETE FROM instance_duplicate_candidate WHERE status='pending' AND evidence_overlap<1"))  # 设定 状态：状态
    max_candidates = 500 # 设定 max_candidates：保存当前步骤处理结果

    def add(kind: str, a: int, b: int, label: str, sim: float) -> None:  # 定义 add：中文字段标签映射
        nonlocal created # 按业务契约完成当前步骤处理
        if a == b or created >= max_candidates:  # 条件判定：a == b or created >= max_candidates:，命中后进入对应处理分支
            return  # 处理return
        src_a, src_b = sorted((a, b)) # 调用 sorted：执行对应业务步骤
        ov = _overlap(db, src_a, src_b) # 调用 _overlap：执行对应业务步骤
        # 证据锚点重叠是跨文档同物的最低可信信号；仅凭同名不建候选
        if ov < 1:
            return  # 处理return
        r = db.execute(text( # 调用 text：执行对应业务步骤
            "INSERT OR IGNORE INTO instance_duplicate_candidate" # 按业务契约完成当前步骤处理
            "(type,source_a,source_b,label,similarity,evidence_overlap,status,created_at) "  # 处理创建时间、状态、中文字段标签映射
            "VALUES(:t,:a,:b,:l,:s,:o,'pending',:c)" # 调用 VALUES：执行对应业务步骤
        ), {"t": kind, "a": src_a, "b": src_b, "l": label, "s": sim,  # 处理中文字段标签映射
            "o": ov, "c": _now()}) # 映射 o → ov, "c": _now()})，用于筛选与中文展示
        created += max(0, r.rowcount or 0) # 调用 max：执行对应业务步骤

    # 同名分组
    groups: dict[str, list[dict]] = {}
    for inst in instances:  # 遍历处理：inst in instances:，逐项执行下方逻辑
        key = _norm(inst["label"]) or _norm(inst["label_en"])  # 设定 key：英文标签、中文字段标签映射
        if key:  # 条件判定：key:，命中后进入对应处理分支
            groups.setdefault(key, []).append(inst) # 调用 append：追加条目到集合
    for key, items in groups.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        if len(items) < 2:  # 条件判定：数据条目，命中后进入对应处理分支
            continue # 按业务契约完成当前步骤处理
        for i in range(len(items)):  # 遍历处理：数据条目，逐项执行下方逻辑
            for j in range(i + 1, len(items)):  # 遍历处理：数据条目，逐项执行下方逻辑
                a, b = items[i], items[j]  # 设定 a, b：数据条目
                kind = "duplicate" if a["ontology_node_id"] == b["ontology_node_id"] else "conflict"  # 设定 kind：本体节点锚点、冲突检测
                sim = 1.0 if _norm(a["label"]) == _norm(b["label"]) else 0.85  # 设定 sim：中文字段标签映射
                add(kind, int(a["id"]), int(b["id"]), a["label"] or b["label"], sim)  # 执行调用：中文字段标签映射

    # 同本体、证据重叠≥2 的异名疑似重复
    by_node: dict[int, list[dict]] = {}
    for inst in instances:  # 遍历处理：inst in instances:，逐项执行下方逻辑
        if inst["ontology_node_id"]:  # 条件判定：本体节点锚点，命中后进入对应处理分支
            by_node.setdefault(int(inst["ontology_node_id"]), []).append(inst)  # 执行调用：本体节点锚点
    for items in by_node.values():  # 遍历处理：数据条目，逐项执行下方逻辑
        for i in range(len(items)):  # 遍历处理：数据条目，逐项执行下方逻辑
            for j in range(i + 1, len(items)):  # 遍历处理：数据条目，逐项执行下方逻辑
                a, b = items[i], items[j]  # 设定 a, b：数据条目
                if _norm(a["label"]) == _norm(b["label"]):  # 条件判定：中文字段标签映射，命中后进入对应处理分支
                    continue  # 已由同名分组覆盖
                if _overlap(db, int(a["id"]), int(b["id"])) >= 2:  # 条件判定：_overlap(db, int(a["id"]), int(b["id"])) >= 2，命中后进入对应处理分支
                    add("duplicate", int(a["id"]), int(b["id"]), a["label"], 0.8)  # 执行调用：中文字段标签映射

    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return {"scanned": len(instances), "newCandidates": created} # 调用 len：获取集合长度


def list_candidates(db: Session, *, status: str | None = None,  # 定义 list_candidates：状态
                    page: int = 1, limit: int = 50) -> dict:  # 设定 页码：分页上限
    where, params = [], {}  # 设定 请求参数：请求参数
    if status:  # 条件判定：状态，命中后进入对应处理分支
        where.append("c.status=:s"); params["s"] = status  # 设定 状态：状态、请求参数
    wsql = " WHERE " + " AND ".join(where) if where else "" # 调用 join：执行对应业务步骤
    total = db.execute(text(  # 设定 总条数：总条数
        f"SELECT COUNT(*) FROM instance_duplicate_candidate c{wsql}"), params).scalar_one()  # 执行调用：请求参数
    rows = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT c.*, a.label AS label_a, b.label AS label_b, "  # 处理中文字段标签映射
        "d.title AS document_a, d2.title AS document_b "  # 处理标题
        "FROM instance_duplicate_candidate c " # 按业务契约完成当前步骤处理
        "LEFT JOIN instance a ON a.id=c.source_a "  # 设定 知识实例：知识实例
        "LEFT JOIN instance b ON b.id=c.source_b "  # 设定 知识实例：知识实例
        "LEFT JOIN document_version dv ON dv.id=a.version_id "  # 设定 文档版本表：版本归属
        "LEFT JOIN document d ON d.id=dv.document_id "  # 设定 浏览器文档对象：文档归属
        "LEFT JOIN document_version dv2 ON dv2.id=b.version_id "  # 设定 文档版本表：版本归属
        "LEFT JOIN document d2 ON d2.id=dv2.document_id "  # 设定 浏览器文档对象：文档归属
        f"{wsql} ORDER BY c.id DESC LIMIT :l OFFSET :o" # 按业务契约完成当前步骤处理
    ), {**params, "l": limit, "o": max(0, (page - 1) * limit)}).mappings().all()  # 执行调用：请求参数、分页上限、页码
    return {"items": [dict(r) for r in rows], "total": int(total), "page": page, "limit": limit}  # 返回数据条目、总条数、分页上限，作为本步骤输出


def decide(db: Session, candidate_id: int, *, decision: str, # 调用 decide：执行对应业务步骤
           user_id: int, user_name: str) -> dict:  # 处理操作人名称、操作人标识
    row = db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT * FROM instance_duplicate_candidate WHERE id=:i"), {"i": candidate_id} # 传入或设定 对应字段：按业务契约赋值
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        raise NotFoundError("重复/冲突候选不存在")  # 抛出异常：NotFoundError("重复/冲突候选不存在")，中止当前流程并向上层传播
    cand = dict(row) # 调用 dict：执行对应业务步骤
    if cand["status"] != "pending":  # 条件判定：状态，命中后进入对应处理分支
        raise ConflictError("该候选已处理")  # 抛出异常：ConflictError("该候选已处理")，中止当前流程并向上层传播
    if decision not in {"merge", "dismiss", "resolve"}:  # 条件判定：decision not in {"merge", "dismiss", "resolve，命中后进入对应处理分支
        raise BadRequestError("决策类型不合法")  # 抛出异常：BadRequestError("决策类型不合法")，中止当前流程并向上层传播
    if decision == "merge" and cand["type"] != "duplicate":  # 条件判定：decision == "merge" and cand["type"] != "dupl，命中后进入对应处理分支
        raise BadRequestError("冲突候选不能自动合并，请人工裁决后标记已处理")  # 抛出异常：BadRequestError("冲突候选不能自动合并，请人工裁决后标记已处理")，中止当前流程并向上层传播

    before = dict(cand) # 调用 dict：执行对应业务步骤
    keep, drop = sorted((int(cand["source_a"]), int(cand["source_b"]))) # 调用 int：转换为整数
    if decision == "merge":  # 条件判定：decision == "merge":，命中后进入对应处理分支
        for table in ("instance_evidence", "instance_view", "instance_domain",  # 遍历处理：table in ("instance_evidence", "instance_vie，逐项执行下方逻辑
                      "instance_task", "instance_node_link"): # 按业务契约完成当前步骤处理
            cols = {r[1] for r in db.execute(text(f"PRAGMA table_info({table})")).all()} # 调用 all：执行对应业务步骤
            if "instance_id" not in cols:  # 条件判定："instance_id" not in cols:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            # 显式按列迁移，避免 SELECT * 列数错位
            col_names = [c for c in cols if c != "instance_id"]
            col_sql = ",".join(col_names) # 调用 join：执行对应业务步骤
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                f"INSERT OR IGNORE INTO {table}(instance_id,{col_sql}) " # 按业务契约完成当前步骤处理
                f"SELECT :k,{col_sql} FROM {table} WHERE instance_id=:d" # 传入或设定 对应字段：按业务契约赋值
            ), {"k": keep, "d": drop}) # 按业务契约完成当前步骤处理
            db.execute(text(f"DELETE FROM {table} WHERE instance_id=:d"), {"d": drop})  # 写入数据库：按业务条件操作真实数据

        # 人工关系修订：先按保留端插入，再删除重复端记录
        rel_rows = db.execute(text(
            "SELECT view_code,source_id,target_id,relation_code,created_by,created_at "  # 处理创建时间、DoDAF 视图码、关系起点、关系终点
            "FROM instance_relation_edit WHERE source_id=:d OR target_id=:d"  # 设定 关系起点：关系终点
        ), {"d": drop}).mappings().all() # 调用 all：执行对应业务步骤
        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "DELETE FROM instance_relation_edit WHERE source_id=:d OR target_id=:d"), {"d": drop})  # 设定 关系起点：关系终点
        for rel in rel_rows:  # 遍历处理：rel in rel_rows:，逐项执行下方逻辑
            s = keep if rel["source_id"] == drop else rel["source_id"]  # 设定 s：关系起点
            t = keep if rel["target_id"] == drop else rel["target_id"]  # 设定 t：关系终点
            if s == t:  # 条件判定：s == t:，命中后进入对应处理分支
                continue # 按业务契约完成当前步骤处理
            db.execute(text(  # 执行数据库：按业务条件操作真实数据
                "INSERT OR IGNORE INTO instance_relation_edit" # 按业务契约完成当前步骤处理
                "(view_code,source_id,target_id,relation_code,deleted,created_by,created_at) "  # 处理创建时间、DoDAF 视图码、关系起点、关系终点
                "VALUES(:c,:s,:t,:r,0,:u,:ts)" # 调用 VALUES：执行对应业务步骤
            ), {"c": rel["view_code"], "s": s, "t": t, "r": rel["relation_code"],  # 处理DoDAF 视图码
                "u": rel["created_by"] or user_id, "ts": rel["created_at"] or _now()})  # 执行调用：创建时间、操作人标识

        db.execute(text(  # 执行数据库：按业务条件操作真实数据
            "UPDATE view_node_binding SET object_id=:k, updated_at=:u " # 传入或设定 对应字段：更新时间
            "WHERE object_type='instance' AND object_id=:d" # 传入或设定 对应字段：知识实例
        ), {"k": keep, "d": drop, "u": _now()}) # 调用 _now：执行对应业务步骤
        db.execute(text("UPDATE instance SET deleted_at=:u WHERE id=:d"),  # 写入数据库：软删除时间、知识实例
                   {"d": drop, "u": _now()}) # 调用 _now：执行对应业务步骤

    status = {"merge": "resolved", "resolve": "resolved", "dismiss": "dismissed"}[decision]  # 设定 状态：状态
    db.execute(text(  # 执行数据库：按业务条件操作真实数据
        "UPDATE instance_duplicate_candidate SET status=:s,decided_at=:t,decided_by=:u "  # 设定 状态：状态
        "WHERE id=:i" # 传入 "WHERE id 参数
    ), {"s": status, "t": _now(), "u": user_id, "i": candidate_id})  # 执行调用：操作人标识、状态
    after = dict(db.execute(text( # 调用 text：执行对应业务步骤
        "SELECT * FROM instance_duplicate_candidate WHERE id=:i"), {"i": candidate_id} # 传入或设定 对应字段：按业务契约赋值
    ).mappings().first() or {}) # 调用 first：执行对应业务步骤
    audit_service.record(db, user_id, user_name, "instance_duplicate_decide",  # 记录审计：审计服务、操作人名称、操作人标识
                         "instance_duplicate_candidate", resource_id=str(candidate_id), # 调用 str：转换为字符串
                         before=before, after={**after, "decision": decision}) # 设定 before：保存当前步骤处理结果
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return after # 返回当前计算或渲染结果

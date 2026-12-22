"""发布前一致性检查（继承裁剪一致性报告五项）。

五项检查（任一 warning 阻止发布）：
1. 无证据实例：instance 无任何 instance_evidence。
2. conflicted 生命周期：knowledge_status='conflicted'。
3. 跨密级引用：实例密级 > 发布者 max_clearance。
4. 越界视图：instance_view.view_code 不在 dodaf_view。
5. 缺失本体节点：ontology_node_id 指向不存在节点。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


@dataclass # 按业务契约完成当前步骤处理
class ConsistencyReport:  # 定义类 ConsistencyReport：承载领域数据结构与行为
    passed: bool = True # 接口入参 passed，由调用方按契约传入
    issues: list[dict] = field(default_factory=list) # 接口入参 issues，由调用方按契约传入

    def add(self, kind: str, target: str, message: str) -> None: # 调用 add：执行对应业务步骤
        self.passed = False # 传入 self.passed 参数
        self.issues.append({"kind": kind, "target": target, "message": message}) # 调用 append：追加条目到集合


def check_instance(db: Session, iid: int, publisher_clearance: int) -> ConsistencyReport: # 调用 check_instance：执行对应业务步骤
    """对单个 instance 做五项一致性检查。"""
    rep = ConsistencyReport() # 调用 ConsistencyReport：执行对应业务步骤
    inst = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM instance WHERE id=:id"), {"id": iid}  # 设定 知识实例：知识实例
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not inst:  # 条件判定：not inst:，命中后进入对应处理分支
        rep.add("missing_instance", str(iid), "实例不存在") # 调用 str：转换为字符串
        return rep # 返回当前计算或渲染结果

    # 1. 无证据
    ev = db.execute(
        text("SELECT COUNT(*) FROM instance_evidence WHERE instance_id=:i"), {"i": iid} # 调用 COUNT：执行对应业务步骤
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    if ev == 0:  # 条件判定：ev == 0:，命中后进入对应处理分支
        rep.add("no_evidence", str(iid), "实例无证据锚点") # 调用 str：转换为字符串

    # 2. conflicted 生命周期
    lc = db.execute(
        text("SELECT knowledge_status FROM knowledge_lifecycle WHERE target_type='instance' AND target_id=:i"), # 传入或设定 对应字段：关系终点、知识实例
        {"i": iid}, # 按业务契约完成当前步骤处理
    ).first() # 调用 first：执行对应业务步骤
    if lc and lc[0] == "conflicted":  # 条件判定：lc and lc[0] == "conflicted":，命中后进入对应处理分支
        rep.add("conflicted_lifecycle", str(iid), "生命周期处于 conflicted") # 调用 str：转换为字符串

    # 3. 跨密级引用
    if inst["classification"] > publisher_clearance:
        rep.add("cross_clearance", str(iid), # 调用 str：转换为字符串
                f"实例密级 {inst['classification']} > 发布者密级 {publisher_clearance}")  # 处理密级

    # 4. 越界视图
    bad_views = db.execute(
        text(  # 处理text(
            "SELECT iv.view_code FROM instance_view iv "  # 处理DoDAF 视图码
            "LEFT JOIN dodaf_view dv ON dv.code=iv.view_code "  # 设定 编码：DoDAF 视图码
            "WHERE iv.instance_id=:i AND dv.code IS NULL" # 传入或设定 对应字段：编码
        ),
        {"i": iid}, # 按业务契约完成当前步骤处理
    ).all()  # 执行调用：).all()
    for (vc,) in bad_views:  # 遍历处理：(vc,) in bad_views:，逐项执行下方逻辑
        rep.add("invalid_view", str(iid), f"视图 {vc} 不在 52 视图定义中") # 调用 str：转换为字符串

    # 5. 缺失本体节点
    node = db.execute(
        text("SELECT COUNT(*) FROM ontology_node WHERE id=:n"),  # 设定 本体节点表：本体节点表
        {"n": inst["ontology_node_id"]},  # 处理本体节点锚点
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    if node == 0:  # 条件判定：节点，命中后进入对应处理分支
        rep.add("missing_node", str(iid), "本体节点不存在") # 调用 str：转换为字符串

    return rep # 返回当前计算或渲染结果


def check_batch(db: Session, instance_ids: list[int], publisher_clearance: int) -> ConsistencyReport: # 调用 check_batch：执行对应业务步骤
    """批量一致性检查：汇总所有实例的问题项。"""
    rep = ConsistencyReport() # 调用 ConsistencyReport：执行对应业务步骤
    for iid in instance_ids:  # 遍历处理：iid in instance_ids:，逐项执行下方逻辑
        sub = check_instance(db, iid, publisher_clearance) # 调用 check_instance：执行对应业务步骤
        if not sub.passed:  # 条件判定：not sub.passed:，命中后进入对应处理分支
            rep.passed = False # 传入 rep.passed 参数
            rep.issues.extend(sub.issues) # 调用 extend：批量合并条目
    return rep # 返回当前计算或渲染结果

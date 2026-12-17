"""发布前一致性检查（继承裁剪一致性报告五项）。

五项检查（任一 warning 阻止发布）：
1. 无证据实例：instance 无任何 instance_evidence。
2. conflicted 生命周期：knowledge_status='conflicted'。
3. 跨密级引用：实例密级 > 发布者 max_clearance。
4. 越界视图：instance_view.view_code 不在 dodaf_view。
5. 缺失本体节点：ontology_node_id 指向不存在节点。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass
class ConsistencyReport:
    passed: bool = True
    issues: list[dict] = field(default_factory=list)

    def add(self, kind: str, target: str, message: str) -> None:
        self.passed = False
        self.issues.append({"kind": kind, "target": target, "message": message})


def check_instance(db: Session, iid: int, publisher_clearance: int) -> ConsistencyReport:
    """对单个 instance 做五项一致性检查。"""
    rep = ConsistencyReport()
    inst = db.execute(
        text("SELECT * FROM instance WHERE id=:id"), {"id": iid}
    ).mappings().first()
    if not inst:
        rep.add("missing_instance", str(iid), "实例不存在")
        return rep

    # 1. 无证据
    ev = db.execute(
        text("SELECT COUNT(*) FROM instance_evidence WHERE instance_id=:i"), {"i": iid}
    ).scalar_one()
    if ev == 0:
        rep.add("no_evidence", str(iid), "实例无证据锚点")

    # 2. conflicted 生命周期
    lc = db.execute(
        text("SELECT knowledge_status FROM knowledge_lifecycle WHERE target_type='instance' AND target_id=:i"),
        {"i": iid},
    ).first()
    if lc and lc[0] == "conflicted":
        rep.add("conflicted_lifecycle", str(iid), "生命周期处于 conflicted")

    # 3. 跨密级引用
    if inst["classification"] > publisher_clearance:
        rep.add("cross_clearance", str(iid),
                f"实例密级 {inst['classification']} > 发布者密级 {publisher_clearance}")

    # 4. 越界视图
    bad_views = db.execute(
        text(
            "SELECT iv.view_code FROM instance_view iv "
            "LEFT JOIN dodaf_view dv ON dv.code=iv.view_code "
            "WHERE iv.instance_id=:i AND dv.code IS NULL"
        ),
        {"i": iid},
    ).all()
    for (vc,) in bad_views:
        rep.add("invalid_view", str(iid), f"视图 {vc} 不在 52 视图定义中")

    # 5. 缺失本体节点
    node = db.execute(
        text("SELECT COUNT(*) FROM ontology_node WHERE id=:n"),
        {"n": inst["ontology_node_id"]},
    ).scalar_one()
    if node == 0:
        rep.add("missing_node", str(iid), "本体节点不存在")

    return rep


def check_batch(db: Session, instance_ids: list[int], publisher_clearance: int) -> ConsistencyReport:
    """批量一致性检查：汇总所有实例的问题项。"""
    rep = ConsistencyReport()
    for iid in instance_ids:
        sub = check_instance(db, iid, publisher_clearance)
        if not sub.passed:
            rep.passed = False
            rep.issues.extend(sub.issues)
    return rep

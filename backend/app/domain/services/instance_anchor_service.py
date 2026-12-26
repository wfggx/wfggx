"""知识实例主类锚点治理（M42：修复 98.85% 实例全部挂 DM2-G01 目标导致的语义塌陷）。

DM2 采用"主类 + 多维侧面"建模：instance_node_link 保存实例的全部语义侧面锚点，
而 instance.ontology_node_id 表示主类。M41 抽取链路把所有实例主类固定为 DM2-G01，
导致语义网按主类分组时全部落入 Goals、52 视图语义区分度退化为同一集合。

本服务按真实侧面锚点的 DM2 数据组语义优先级，重新选择主类锚点：
- 仅调整 instance.ontology_node_id，不新增实例、不新增锚点、不修改证据；
- 若实例只有 Goals 侧面，保留 Goals，保证零臆造；
- 幂等执行，供新文档导入全链路自动调用。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

from collections import Counter, defaultdict  # 统计与分组

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

# 主类语义优先级：具体实体/活动/规则优先于抽象目标侧面
ANCHOR_PRIORITY: tuple[str, ...] = (
    "Performer", "Organization", "Person", "Activities", "Activity", "Action",  # 按业务契约完成当前步骤处理
    "ResourceFlows", "ResourceFlow", "Rules", "Rule", "Measures", "Measure",  # 按业务契约完成当前步骤处理
    "InformationAndData", "Information", "Data", "Locations", "Location",  # 按业务契约完成当前步骤处理
    "Services", "System", "Capability", "TrainingSkillEducation", "Project",  # 按业务契约完成当前步骤处理
    "Task", "Event", "Goals", "Objective",  # 按业务契约完成当前步骤处理
)
PRIORITY_INDEX = {g: i for i, g in enumerate(ANCHOR_PRIORITY)}  # 数据组 → 优先级序号
FALLBACK_PRIORITY = len(ANCHOR_PRIORITY)  # 未列入数据组排在最后


def _rank(group: str | None) -> int:  # 数据组优先级
    """返回数据组优先级序号，数值越小越适合作为主类。"""
    return PRIORITY_INDEX.get(str(group or ""), FALLBACK_PRIORITY)  # 未知组兜底


def reanchor(db: Session) -> dict:  # 重选主类锚点
    """按真实侧面锚点重选实例主类，返回按新数据组统计的变更数。"""
    rows = db.execute(text(  # 读取全部实例主类与多维侧面锚点
        "SELECT i.id, i.ontology_node_id AS primary_id, pg.data_group AS primary_group, "  # 按业务契约完成当前步骤处理
        "il.ontology_node_id AS aspect_id, ag.data_group AS aspect_group "  # 按业务契约完成当前步骤处理
        "FROM instance i "  # 按业务契约完成当前步骤处理
        "LEFT JOIN ontology_node pg ON pg.id=i.ontology_node_id "  # 按业务契约完成当前步骤处理
        "JOIN instance_node_link il ON il.instance_id=i.id "  # 按业务契约完成当前步骤处理
        "JOIN ontology_node ag ON ag.id=il.ontology_node_id "  # 按业务契约完成当前步骤处理
        "WHERE i.deleted_at IS NULL"  # 按业务契约完成当前步骤处理
    )).all()  # 取得锚点明细
    aspects: dict[int, list[tuple[int, str]]] = defaultdict(list)  # 实例 → 侧面列表
    primary: dict[int, tuple[int | None, str | None]] = {}  # 实例 → 当前主类
    for iid, pid, pgroup, aid, agroup in rows:  # 逐条归组
        primary[int(iid)] = (pid, pgroup)  # 记录当前主类
        aspects[int(iid)].append((int(aid), str(agroup or "")))  # 收集侧面
    moved: Counter = Counter()  # 新主类组统计
    for iid, links in aspects.items():  # 逐实例评估
        pid, pgroup = primary[iid]  # 当前主类
        cur_rank = _rank(pgroup)  # 当前主类优先级
        best = min(links, key=lambda x: (_rank(x[1]), x[0]))  # 选最高优先级的真实侧面
        if _rank(best[1]) < cur_rank and best[0] != pid:  # 存在更贴切主类
            db.execute(text(  # 仅更新主类锚点，不改侧面与证据
                "UPDATE instance SET ontology_node_id=:nid WHERE id=:iid"  # 按业务契约完成当前步骤处理
            ), {"nid": best[0], "iid": iid})  # 绑定参数
            moved[best[1]] += 1  # 累计变更
    db.commit()  # 原子提交
    return {"reanchored": sum(moved.values()), "byGroup": dict(moved)}  # 返回真实变更统计


def ensure(db: Session) -> dict:  # 幂等自举入口
    """全链路调用入口：幂等重选主类锚点。"""
    return reanchor(db)  # 复用重选逻辑

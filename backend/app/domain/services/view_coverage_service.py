"""DoDAF 视图真实关系挂接补齐（M38 引入，M40 补全显示不全问题）。

问题背景：M37 已把 52 视图投影切换为真实数据，但 instance_view 只按
七要素角色与少量 element_type 固定挂接；M38 又仅按 dodaf_view.rel_codes_json
中手写的关系码（多数视图只有 0~2 个且常未命中）挂接，导致 31 个非 gap 视图
里仍有 4 个为 0、15 个仅十几条实例，且视图内真实关系的端点常不在同一视图
而被 relations_for_view 丢弃，用户看到"数据显示不全"。

M40 挂接原则（不新增实例、不新增关系、不产生演示数据）：
1. 读取 dodaf_view.rel_codes_json 中的 DM2 关系码（R-06 规范为 R06），
   把真实 instance_relation 中同码关系的两端实例挂入该视图；
2. 关系端点闭包：视图内已挂接实例参与的所有真实关系，把另一端实例一并挂入，
   保证该视图投影不会因端点缺失而漏掉真实边；
3. 语义归属：按 DoDAF 2.02 视图要素与 DM2 数据组的语义对照，把主锚点或
   任一本体锚点属于该视图数据组的真实实例挂入视图，使非 gap 视图真实有数据；
4. 明确标注为 gap 的视图不参与挂接，保持客观空态与缺口说明。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import json  # 解析视图关系码配置

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

# 非 gap 视图的语义归属：视图码 → 允许挂接的 DM2 数据组；空元组表示全量实例。
# 仅决定"哪些真实实例归属该视图"，不生成任何新实例、新关系或演示数据。
VIEW_DATA_GROUPS: dict[str, tuple[str, ...]] = {
    "AV-1": (),  # 概览与摘要：覆盖全库真实实例，与统计卡口径一致
    "AV-2": (),  # 集成字典：收录全部真实实例
    "CV-1": ("Goals", "Capability", "Objective"),  # 愿景：目标与能力
    "CV-2": ("Capability", "Goals"),  # 能力分类：能力与高层目标
    "CV-3": ("Capability", "Task", "Project"),  # 能力分段：能力/任务/项目
    "CV-4": ("Capability", "Task", "ResourceFlows", "ResourceFlow"),  # 能力依赖
    "CV-5": ("Capability", "Organization", "Performer", "Project"),  # 能力-组织发展
    "CV-6": ("Capability", "Activities", "Activity", "Task"),  # 能力-作战活动
    "DIV-1": (),  # 概念数据模型：覆盖全部真实实体
    "DIV-2": ("InformationAndData", "Information", "Data", "ResourceFlows"),  # 逻辑数据模型
    "OV-1": ("Activities", "Activity", "Task", "Performer", "Locations"),  # 高级作战概念图
    "OV-2": ("ResourceFlows", "ResourceFlow", "InformationAndData"),  # 作战资源流描述
    "OV-3": ("ResourceFlows", "Activities", "Performer", "InformationAndData"),  # 作战资源流矩阵
    "OV-4": ("Performer", "Organization", "Person", "Locations"),  # 组织关系图
    "OV-5a": ("Activities", "Activity", "Task", "Action"),  # 作战活动分解树
    "OV-5b": ("Activities", "Activity", "Task", "Action"),  # 作战活动模型
    "OV-6a": ("Rules", "Rule", "Measures", "Measure"),  # 作战规则模型
    "OV-6b": ("Rules", "Rule", "Event", "Activities"),  # 状态转换描述
    "OV-6c": ("Rules", "Rule", "Event", "Activities", "ResourceFlows"),  # 事件追踪描述
    "PV-2": ("Project", "Task", "Capability", "Event"),  # 项目时间进度
    "SV-1": ("System", "Services", "Performer", "ResourceFlows"),  # 系统接口描述
    "SV-2": ("ResourceFlows", "ResourceFlow", "System", "InformationAndData"),  # 系统资源流描述
    "SV-3": ("System", "Services", "Performer"),  # 系统-系统矩阵
    "SV-4": ("System", "Activities", "Activity", "Action"),  # 系统功能描述
    "SV-5a": ("Activities", "Activity", "Task", "System", "Capability"),  # 活动到系统功能追溯
    "SV-5b": ("Activities", "Activity", "Task", "System", "Capability"),  # 活动到系统追溯
    "SV-6": ("ResourceFlows", "ResourceFlow", "System", "InformationAndData"),  # 系统资源流矩阵
    "SV-10a": ("Rules", "Rule", "Measures", "System"),  # 系统规则模型
    "SV-10b": ("Rules", "Rule", "Event", "System"),  # 系统状态转换
    "SV-10c": ("Rules", "Rule", "Event", "Activities", "System"),  # 系统事件追踪
    "StdV-1": ("Rules", "Rule", "Measures", "Measure", "Information"),  # 标准配置文件
}


def _norm_rel_code(raw: str) -> str:
    """把视图配置中的 R-06 规范为本体关系码 R06。"""
    code = str(raw or "").strip().upper().replace("-", "")  # 去连字符并转大写
    return code  # 返回规范关系码


def _view_rel_codes(db: Session) -> list[tuple[str, list[str], str]]:
    """读取所有非缺口视图的关系码配置与覆盖类型。"""
    rows = db.execute(text(  # 查询视图定义
        "SELECT code, rel_codes_json, coverage FROM dodaf_view "  # 视图码、关系码、覆盖标签
        "WHERE coverage != 'gap' ORDER BY code"  # 缺口视图保持客观空态
    )).mappings().all()  # 取映射行
    out: list[tuple[str, list[str], str]] = []  # 结果列表
    for r in rows:  # 遍历视图
        try:  # 容错解析 json
            raw = json.loads(r["rel_codes_json"] or "[]")  # 解析关系码数组
        except (ValueError, TypeError):  # 非法配置视作空
            raw = []  # 容错为空列表
        codes = [_norm_rel_code(x) for x in raw if _norm_rel_code(x)]  # 规范化关系码
        out.append((str(r["code"]), codes, str(r["coverage"])))  # 收集视图配置
    return out  # 返回视图配置清单


def _link(db: Session, view_code: str, instance_ids: set[int]) -> int:
    """幂等写入视图归属，返回本次新增条数。"""
    added = 0  # 新增挂接计数
    for iid in instance_ids:  # 遍历待挂接实例
        cur = db.execute(text(  # 幂等写入视图归属
            "INSERT OR IGNORE INTO instance_view(instance_id,view_code) VALUES(:i,:v)"
        ), {"i": int(iid), "v": view_code})  # 绑定参数
        added += int(cur.rowcount or 0)  # 累计真实新增
    return added  # 返回新增数


def _semantic_ids(db: Session, view_code: str, groups: tuple[str, ...]) -> set[int]:
    """按视图语义数据组取真实实例编号；空元组表示该视图收录全量实例。

    M42：按实例主类锚点（instance.ontology_node_id）归属，不再把全部多维侧面
    都纳入，否则所有视图因侧面交叉而饱和为同一集合（Jaccard=1.0）。
    """
    if not groups:  # 空元组表示全量实例
        rows = db.execute(text(  # 查询全部有效实例
            "SELECT id FROM instance WHERE deleted_at IS NULL"  # 排除软删
        )).all()  # 取得结果
        return {int(r[0]) for r in rows}  # 返回编号集合
    marks = ",".join(f":g{n}" for n in range(len(groups)))  # 构造参数占位
    params = {f"g{n}": g for n, g in enumerate(groups)}  # 绑定数据组名称
    rows = db.execute(text(  # 按主类锚点匹配数据组
        "SELECT DISTINCT i.id FROM instance i "  # 有效实例
        "JOIN ontology_node ond ON ond.id=i.ontology_node_id "  # 主类锚点
        "WHERE i.deleted_at IS NULL "  # 排除软删
        f"AND ond.data_group IN ({marks})"  # 主类数据组命中
    ), params).all()  # 绑定数据组参数
    return {int(r[0]) for r in rows}  # 返回编号集合


def _closure_ids(db: Session, view_code: str, seed: set[int]) -> set[int]:
    """关系端点闭包：已挂接实例参与的真实关系，两端同时归属该视图。"""
    if not seed:  # 无种子实例直接返回空
        return set()  # 返回空集合
    marks = ",".join(f":s{n}" for n in range(len(seed)))  # 构造参数占位
    params = {f"s{n}": iid for n, iid in enumerate(seed)}  # 绑定种子实例
    params["vc"] = view_code  # 绑定视图码
    rows = db.execute(text(  # 查询种子参与的全部真实关系两端
        "SELECT DISTINCT r.source_id, r.target_id FROM instance_relation r "  # 真实关系
        "JOIN instance s ON s.id=r.source_id AND s.deleted_at IS NULL "  # 源实例有效
        "JOIN instance t ON t.id=r.target_id AND t.deleted_at IS NULL "  # 目标实例有效
        f"WHERE r.source_id IN ({marks}) OR r.target_id IN ({marks})"  # 任一端命中种子
    ), params).all()  # 取得关系端点
    out: set[int] = set()  # 端点集合
    for src, dst in rows:  # 逐条关系
        out.add(int(src))  # 纳入源实例
        out.add(int(dst))  # 纳入目标实例
    return out  # 返回完整端点集合


def project_views(db: Session) -> dict:
    """用真实实例关系与视图语义补齐视图挂接，返回变更统计。"""
    added = 0  # 累计新增挂接
    touched_views: list[str] = []  # 发生变化的视图
    for code, codes, _coverage in _view_rel_codes(db):  # 遍历非缺口视图
        target: set[int] = set()  # 当前视图应挂接的真实实例
        if codes:  # 视图定义了 DM2 关系码
            marks = ",".join(f":c{i}" for i in range(len(codes)))  # 构造参数占位
            params = {f"c{i}": c for i, c in enumerate(codes)}  # 绑定关系码参数
            rows = db.execute(text(  # 读取同码真实关系两端实例
                f"SELECT DISTINCT r.source_id, r.target_id FROM instance_relation r "  # 真实实例关系
                f"JOIN instance s ON s.id=r.source_id AND s.deleted_at IS NULL "  # 源实例有效
                f"JOIN instance t ON t.id=r.target_id AND t.deleted_at IS NULL "  # 目标实例有效
                f"WHERE r.relation_code IN ({marks})"  # 按视图定义的关系码筛选
            ), params).all()  # 取得关系行
            for src, dst in rows:  # 逐条关系挂接两端实例
                target.add(int(src))  # 源实例
                target.add(int(dst))  # 目标实例
        if code in VIEW_DATA_GROUPS:  # 按 DoDAF 视图语义挂接对应 DM2 数据组实例
            target.update(_semantic_ids(db, code, VIEW_DATA_GROUPS[code]))  # 合并语义归属实例
        before = db.execute(text("SELECT COUNT(*) FROM instance_view WHERE view_code=:vc"),
                            {"vc": code}).scalar_one()  # 记录挂接前数量
        seed = target | {int(r[0]) for r in db.execute(  # 合并已有挂接，保留历史与人工归属
            text("SELECT instance_id FROM instance_view WHERE view_code=:vc"), {"vc": code}
        ).all()}  # 取得既有归属
        target.update(_closure_ids(db, code, seed))  # 关系端点闭包，避免视图内关系被端点缺失丢弃
        added += _link(db, code, target)  # 幂等写入新挂接
        after = db.execute(text("SELECT COUNT(*) FROM instance_view WHERE view_code=:vc"),
                           {"vc": code}).scalar_one()  # 记录挂接后数量
        if after > before:  # 有真实新增
            touched_views.append(code)  # 记录视图
    db.commit()  # 提交挂接变更
    return {"addedLinks": added, "views": touched_views}  # 返回统计


def _target_for_view(db: Session, code: str, codes: list[str]) -> set[int]:
    """计算单个视图应挂接的真实实例集合（关系码 + 主类语义 + 端点闭包）。"""
    target: set[int] = set()  # 当前视图应挂接的真实实例
    if codes:  # 视图定义了 DM2 关系码
        marks = ",".join(f":c{i}" for i in range(len(codes)))  # 构造参数占位
        params = {f"c{i}": c for i, c in enumerate(codes)}  # 绑定关系码参数
        rows = db.execute(text(  # 读取同码真实关系两端实例
            f"SELECT DISTINCT r.source_id, r.target_id FROM instance_relation r "
            f"JOIN instance s ON s.id=r.source_id AND s.deleted_at IS NULL "
            f"JOIN instance t ON t.id=r.target_id AND t.deleted_at IS NULL "
            f"WHERE r.relation_code IN ({marks})"
        ), params).all()  # 取得关系行
        for src, dst in rows:  # 逐条关系挂接两端实例
            target.add(int(src))  # 源实例
            target.add(int(dst))  # 目标实例
    if code in VIEW_DATA_GROUPS:  # 按 DoDAF 视图语义挂接对应 DM2 数据组实例
        target.update(_semantic_ids(db, code, VIEW_DATA_GROUPS[code]))  # 合并语义归属实例
    target.update(_closure_ids(db, code, target))  # 关系端点闭包，避免视图内关系被端点缺失丢弃
    return target  # 返回应挂接集合


def rebuild_views(db: Session) -> dict:
    """按当前真实主类锚点与证据门控关系整体重算 52 视图挂接（清理 M40 历史饱和归属）。"""
    all_views = db.execute(text("SELECT code, coverage FROM dodaf_view")).all()  # 读取全部视图
    gap_codes = [str(code) for code, cov in all_views if str(cov) == "gap"]  # 权威缺口视图
    if gap_codes:  # 清理缺口视图残留挂接
        marks = ",".join(f":g{i}" for i in range(len(gap_codes)))  # 占位符
        db.execute(text(f"DELETE FROM instance_view WHERE view_code IN ({marks})"),  # 删除残留
                   {f"g{i}": c for i, c in enumerate(gap_codes)})  # 绑定参数
    total = 0  # 累计挂接数
    by_view: dict[str, int] = {}  # 分视图统计
    for code, codes, _coverage in _view_rel_codes(db):  # 遍历非缺口视图
        target = _target_for_view(db, code, codes)  # 计算真实归属集合
        db.execute(text("DELETE FROM instance_view WHERE view_code=:vc"), {"vc": code})  # 清理旧投影
        added = _link(db, code, target)  # 幂等写入新归属
        total += len(target)  # 累计真实归属
        by_view[code] = len(target)  # 记录分视图规模
    db.commit()  # 原子提交
    return {"totalLinks": total, "views": by_view}  # 返回真实统计


def ensure(db: Session) -> dict:
    """幂等自举入口：启动与导入全链路末尾调用，不改变既有人工修订。"""
    return project_views(db)  # 复用挂接逻辑

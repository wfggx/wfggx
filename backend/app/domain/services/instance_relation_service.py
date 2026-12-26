"""实例间真实关系构建服务（M37 引入，M42 证据门控重构）。

原则：绝不臆造关系，也绝不做本体边的 8×8 笛卡尔积展开。
M42 诊断发现旧版 17,157 条实例关系中 94% 来自 304 条本体边的模板乘积，
出现"deployment 实例化 deployment"、跨文档乱连等伪语义边。现改为：
- CO_OCCUR：两个实例在同一真实段落证据中共现（source_ref=evidence:paragraph:<id>）；
- Rxx：两端实例必须先在真实段落共现，且其本体侧面之间存在语义兼容的 DM2 本体边，
  才派生证据门控关系（source_ref=evidence:paragraph:<pid>|ontology_edge:<eid>）；
- 类级元关系（R01/R02/R07/R28/R29/R30/R31/R32/R37）不直接在实例对之间展开；
- 排除同名实例之间的自指误连。

构建幂等：按来源重建 instance_relation，保留人工修订层 instance_relation_edit 不动。
提供视图维度查询，供 52 视图投影与智能问答复用。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

from datetime import datetime, timezone  # 统一时间戳口径

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

# 仅类/元层级成立的 DM2 关系码：不可直接套在实例对之间
META_RELATION_CODES = frozenset({"R01", "R02", "R07", "R28", "R29", "R30", "R31", "R32", "R37"})
# 证据门控的最大单段落共现实例数，避免长清单段落产生组合噪声
MAX_PER_PARAGRAPH = 6


def _now() -> str:  # 统一 UTC ISO 时间
    return datetime.now(timezone.utc).isoformat()  # 返回带时区的 ISO 字符串


def _co_occurrence_map(db: Session) -> dict[tuple[int, int], int]:  # 真实同段共现索引
    """从真实 evidence + instance_evidence 提取同段共现实例对及其段落编号。"""
    rows = db.execute(text(  # 查询实例证据与段落归属
        "SELECT e.paragraph_id, ie.instance_id "  # 段落编号与实例编号
        "FROM instance_evidence ie "  # 实例证据关联表
        "JOIN evidence e ON e.id=ie.evidence_id "  # 关联真实证据锚点
        "JOIN instance i ON i.id=ie.instance_id "  # 关联有效实例
        "WHERE i.deleted_at IS NULL AND e.paragraph_id IS NOT NULL "  # 排除软删与无段落证据
        "ORDER BY e.paragraph_id, ie.instance_id"  # 稳定排序便于截断
    )).all()  # 取得全部行
    by_para: dict[int, list[int]] = {}  # 按段落聚合实例
    for pid, iid in rows:  # 逐条证据归组
        members = by_para.setdefault(int(pid), [])  # 取当前段落实例集合
        if int(iid) not in members:  # 去重，同一实例同段多证据只计一次
            members.append(int(iid))  # 记录实例编号
    pairs: dict[tuple[int, int], int] = {}  # 有序实例对 → 首个共现段落编号
    for pid, members in by_para.items():  # 遍历每个真实段落
        if len(members) < 2:  # 单实例段落不构成关系
            continue  # 跳过
        capped = sorted(members)[:MAX_PER_PARAGRAPH]  # 控制单段组合规模
        for idx, a in enumerate(capped):  # 枚举有序实例对
            for b in capped[idx + 1:]:  # 后半段配对避免重复
                pairs.setdefault((a, b), int(pid))  # 记录真实共现段落
    return pairs  # 返回共现索引


def _label_index(db: Session) -> dict[int, str]:  # 实例名称索引
    """读取实例标准化名称，用于排除同名实例之间的伪语义关系。"""
    return {int(iid): str(label or "").strip().lower()  # 归一化名称
            for iid, label in db.execute(text(  # 查询实例名称
                "SELECT id, COALESCE(label_en, label) FROM instance WHERE deleted_at IS NULL"
            )).all()}  # 构建字典


def _ontology_pairs(db: Session, co_occur: dict[tuple[int, int], int],
                    labels: dict[int, str]) -> list[tuple]:  # 证据门控本体派生关系
    """仅对真实共现实例对，按其本体侧面之间的 DM2 关系码派生实例关系。"""
    links = db.execute(text(  # 读取实例的本体节点锚点
        "SELECT il.instance_id, il.ontology_node_id "  # 实例编号与本体节点编号
        "FROM instance_node_link il "  # 实例节点锚点表
        "JOIN instance i ON i.id=il.instance_id "  # 关联有效实例
        "WHERE i.deleted_at IS NULL"  # 排除软删实例
    )).all()  # 取得全部锚点
    by_node: dict[int, list[int]] = {}  # 本体节点 → 实例集合
    for iid, nid in links:  # 逐条锚点归组
        by_node.setdefault(int(nid), []).append(int(iid))  # 记录实例编号
    rows = db.execute(text(  # 读取真实本体边
        "SELECT id, source_id, target_id, relation_code FROM ontology_edge ORDER BY id"
    )).all()  # 取得全部本体边（不再 4000 硬截断）
    out: list[tuple] = []  # 派生关系列表
    for eid, sid, tid, code in rows:  # 遍历每条本体边
        code = str(code or "").strip().upper()  # 规范化关系码
        if code in META_RELATION_CODES:  # 类级元关系不在实例对展开
            continue  # 跳过
        left = by_node.get(int(sid), [])  # 起点锚定的实例
        right = by_node.get(int(tid), [])  # 终点锚定的实例
        if not left or not right:  # 任一端无实例锚点即无法派生
            continue  # 跳过
        left_set, right_set = set(left), set(right)  # 集合加速交集判定
        for a, b in co_occur:  # 只枚举真实同段共现的实例对
            if a not in left_set or b not in right_set:  # 两端未同时锚定到该本体边
                continue  # 跳过
            if labels.get(a) and labels.get(a) == labels.get(b):  # 同名实例互指无语义
                continue  # 跳过
            pid = co_occur[(a, b)]  # 真实共现段落编号
            out.append((a, b, code, f"evidence:paragraph:{pid}|ontology_edge:{eid}", 0.85))  # 证据门控关系
    return out  # 返回派生关系列表


def rebuild(db: Session) -> dict:  # 幂等重建实例关系
    """从真实共现证据与证据门控的本体契约重建 instance_relation，返回各类关系数量。"""
    co_occur = _co_occurrence_map(db)  # 真实同段共现索引
    labels = _label_index(db)  # 实例名称索引
    co = [(a, b, "CO_OCCUR", f"evidence:paragraph:{pid}", 0.7)  # 共现关系
          for (a, b), pid in co_occur.items()]  # 生成清单
    onto = _ontology_pairs(db, co_occur, labels)  # 证据门控本体派生关系
    merged: dict[tuple[int, int, str], tuple] = {}  # 按 (源,目标,关系码) 去重
    for item in onto + co:  # 本体契约优先，共现补充
        merged.setdefault((item[0], item[1], item[2]), item)  # 保留首次命中来源
    db.execute(text("DELETE FROM instance_relation"))  # 清空旧派生关系，保留人工修订层
    ts = _now()  # 统一创建时间
    for (a, b, code, ref, conf) in merged.values():  # 批量写入真实关系
        db.execute(text(  # 插入或忽略重复关系
            "INSERT OR IGNORE INTO instance_relation"
            "(source_id,target_id,relation_code,source_ref,confidence,created_at) "
            "VALUES(:s,:t,:r,:ref,:cf,:ts)"  # 参数占位
        ), {"s": a, "t": b, "r": code, "ref": ref, "cf": conf, "ts": ts})  # 绑定参数
    db.commit()  # 原子提交
    return {  # 返回构建统计
        "total": len(merged),  # 总关系数
        "coOccur": len(co),  # 同段共现数
        "ontologyDerived": len(onto),  # 证据门控本体派生数
        "evidenceGated": True,  # 明确标记全部关系均有证据门控
    }  # 结束返回


def ensure(db: Session) -> dict:  # 空库首次自举
    """仅当 instance_relation 为空且存在实例时自动构建。"""
    n = db.execute(text("SELECT COUNT(*) FROM instance_relation")).scalar_one()  # 统计已有关系
    if n > 0:  # 已有关系则不重复构建
        return {"total": n, "built": False}  # 返回现状
    inst = db.execute(text("SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL")).scalar_one()  # 统计实例
    if inst == 0:  # 空库无需构建
        return {"total": 0, "built": False}  # 返回空结果
    result = rebuild(db)  # 执行真实关系构建
    return {**result, "built": True}  # 标记本次已构建


def relations_for_view(db: Session, code: str, max_clearance: int,  # 视图真实关系
                       instance_ids: list[int] | None = None,  # 可选实例范围
                       limit: int = 200,  # 结果总上限
                       per_code: int = 8) -> list[dict]:  # 关系码配额，可由投影放宽以展示全量
    """返回某视图内两端都合规的关系，带端点名称与证据来源。"""
    where = ["i1.classification<=:mc", "i2.classification<=:mc",  # 两端密级过滤
             "i1.deleted_at IS NULL", "i2.deleted_at IS NULL"]  # 排除软删实例
    params: dict = {"mc": max_clearance, "c": code, "lim": limit}  # 查询参数
    join_view = "JOIN instance_view iv1 ON iv1.instance_id=r.source_id AND iv1.view_code=:c "  # 源实例视图归属
    join_view += "JOIN instance_view iv2 ON iv2.instance_id=r.target_id AND iv2.view_code=:c "  # 目标实例视图归属
    if instance_ids is not None:  # 已按筛选条件取得实例集合时进一步收紧
        if not instance_ids:  # 集合为空直接返回
            return []  # 无关系
        marks = ",".join(f":i{n}" for n in range(len(instance_ids)))  # 参数占位串
        where.append(f"r.source_id IN ({marks}) AND r.target_id IN ({marks})")  # 限定端点
        params.update({f"i{n}": v for n, v in enumerate(instance_ids)})  # 绑定实例编号
    params["per_code"] = max(1, int(per_code))  # 每种关系码配额，投影可按真实规模放宽
    rows = db.execute(text(  # 查询真实实例关系（按关系码配额抽样，避免单一关系淹没视图）
        "WITH ranked AS ("  # 窗口排序 CTE
        "SELECT r.id, r.source_id, r.target_id, r.relation_code, r.source_ref, r.confidence, "  # 关系字段
        "i1.label AS source_label, i2.label AS target_label, "  # 端点名称
        "g1.data_group AS source_group, g2.data_group AS target_group, "  # 端点 DM2 数据组
        "ROW_NUMBER() OVER (PARTITION BY r.relation_code "  # 按关系码分组编号
        "ORDER BY (r.source_ref LIKE 'evidence:%') DESC, r.id) AS rn "  # 证据共现优先
        "FROM instance_relation r "  # 关系表
        + join_view  # 视图归属约束
        + "JOIN instance i1 ON i1.id=r.source_id "  # 源实例
        + "JOIN instance i2 ON i2.id=r.target_id "  # 目标实例
        + "LEFT JOIN ontology_node g1 ON g1.id=i1.ontology_node_id "  # 源本体组
        + "LEFT JOIN ontology_node g2 ON g2.id=i2.ontology_node_id "  # 目标本体组
        + "WHERE " + " AND ".join(where) + ") "  # 组合过滤条件
        + "SELECT * FROM ranked WHERE rn<=:per_code "  # 每类关系码限额
        + "ORDER BY (relation_code='CO_OCCUR') DESC, relation_code, rn LIMIT :lim"  # 证据共现优先，再按码轮转
    ), params).mappings().all()  # 映射为字典行
    result = []  # 组装结果
    for r in rows:  # 逐条转换
        d = dict(r)  # 字典化
        d["source"] = f"i{d['source_id']}"  # 前端图节点编号
        d["target"] = f"i{d['target_id']}"  # 前端图节点编号
        d["relation"] = d["relation_code"]  # 统一关系字段
        result.append(d)  # 追加关系
    return result  # 返回关系列表

"""M44 四维归属确定性回填服务：实例 → 本体节点/证据段落 → DM2 数据组 + ART 任务码。

原则：只依据真实证据与权威本体标题做确定性匹配，不臆造任务归属。
- 领域维（instance_domain）：取实例挂接的 L0/L1 本体节点 data_group，权威且 100% 可追溯；
- 任务维（instance_task）：把实例标签、本体节点标签与证据段落的英文实词，
  与 900 条 ART 任务标题的英文实词做交集，取命中词数最多的任务码（须 ≥1 个实词）。
新文档提升实例时调用 backfill_single；存量修复与运维重建调用 backfill_all。
"""
from __future__ import annotations  # 延迟注解求值，兼容低版本 Python

import re  # 英文实词切分
# 候选任务计票与实词倒排索引容器
from collections import Counter, defaultdict  # 候选任务计票
from typing import Any  # 类型注解

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 数据库会话

# 停用词：高频但无任务区分度的通用词，避免把所有实例误挂到同一任务
STOPWORDS = frozenset({
    # 介词、连词与指代
    "with", "from", "that", "this", "their", "they", "have", "been", "which",
    # 状语与范围词
    "about", "into", "when", "where", "will", "shall", "under", "between",
    # 时序与比较词
    "through", "during", "after", "before", "other", "same", "such", "than",
    # 数量与泛指词
    "then", "also", "each", "both", "more", "most", "some", "only", "using",
    # 动作泛词
    "used", "unit", "units", "force", "forces", "army", "tactical", "operations",
    # 操作泛词
    "operation", "conduct", "perform", "action", "actions", "support", "supported",
})


def _tokens(value: Any) -> set[str]:  # 提取有区分度的英文实词
    """切分 ≥4 字符英文词并剔除停用词，作为确定性匹配的最小证据单元。"""
    # 统一转小写后切词，剔停用词
    return {w for w in re.findall(r"[a-z]{4,}", str(value or "").lower()) if w not in STOPWORDS}  # 返回实词集合


def _task_index(db: Session) -> tuple[dict[str, set[str]], dict[str, str]]:  # 构建 ART 任务倒排索引
    """返回 实词→任务码集合 与 任务码→DM2 基础数据组 两张权威映射。"""
    # 读取 900 条 ART 任务标题与基础数据组
    rows = db.execute(text(  # 读取权威任务清单
        "SELECT task_code, title_en, foundation_group FROM domain_ontology_task"  # 权威任务标题
    )).all()  # 取得全部任务
    # 实词 → 候选任务码集合
    index: dict[str, set[str]] = defaultdict(set)  # 实词 → 候选任务码
    # 任务码 → 权威基础数据组
    groups: dict[str, str] = {}  # 任务码 → 权威数据组
    for code, title_en, group in rows:  # 遍历任务
        # 记录该任务的基础数据组，供缺组时兜底
        groups[str(code)] = str(group or "")  # 记录基础数据组
        # 把标题每个实词追加到倒排索引
        for word in _tokens(title_en):  # 遍历标题实词
            index[word].add(str(code))  # 写入倒排索引
    # 返回索引与分组，供单实例或批量匹配复用
    return dict(index), groups  # 返回索引与分组


def _evidence_for(db: Session) -> dict[int, list[str]]:  # 批量加载实例证据文本
    """按实例聚合证据段落文本（截断到 3000 字符），用于实词匹配。"""
    # 实例 ID → 段落文本列表
    out: dict[int, list[str]] = defaultdict(list)  # 实例 ID → 段落文本列表
    # 关联实例证据、证据主表与段落正文
    rows = db.execute(text(  # 关联实例证据与段落
        "SELECT ie.instance_id, p.text FROM instance_evidence ie "
        "JOIN evidence e ON e.id=ie.evidence_id JOIN paragraph p ON p.id=e.paragraph_id"  # 段落原文
    )).all()  # 取得全部证据文本
    for iid, para in rows:  # 遍历证据
        # 只收非空文本并截断，避免长段落拖慢批量回填
        if para:  # 仅收非空文本
            out[int(iid)].append(str(para)[:3000])  # 截断以控制内存
    # 返回按实例聚合的证据文本
    return dict(out)  # 返回聚合结果


def _dimensions_for(db: Session, iid: int, label: str, label_en: str,
                    node_groups: list[str], node_labels: list[str],
                    para_texts: list[str], index: dict[str, set[str]],
                    groups: dict[str, str]) -> tuple[list[str], list[str]]:  # 计算单实例维度
    """基于标签、本体节点与证据段落确定性推导 (domain_group, task_code) 列表。"""
    # 实例自身英文标签优先，其次中文主名
    words = _tokens(label_en or label)  # 实例自身实词
    # 合并挂接本体的中英标签实词
    for nl in node_labels:  # 遍历挂接本体标签
        words |= _tokens(nl)  # 合并本体实词
    # 合并真实证据段落实词
    for pt in para_texts:  # 遍历证据段落
        words |= _tokens(pt)  # 合并证据实词
    # 对命中的任务码按实词命中次数计票
    votes: Counter[str] = Counter()  # 候选任务码计票
    for word in words:  # 遍历实例实词
        # 一个实词可命中多个 ART 任务标题
        for code in index.get(word, ()):  # 命中倒排索引
            votes[code] += 1  # 累计命中次数
    # 只取证据最强的一个任务码，避免过度挂接
    tasks = [c for c, _ in votes.most_common(1)]  # 只取证据最强的一个任务码，避免过度挂接
    # 领域维优先取本体节点的权威 data_group
    domains: list[str] = []  # 数据组列表
    for g in node_groups:  # 遍历本体节点的权威 data_group
        # 去重并跳过空值
        if g and g not in domains:  # 非空且未重复
            domains.append(str(g))  # 写入领域维
    # 本体缺组时用任务的基础数据组兜底
    if not domains and tasks:  # 本体节点缺 data_group 时
        g = groups.get(tasks[0])  # 退回任务的基础数据组
        # 有权威值才写入
        if g:  # 有权威值
            domains.append(g)  # 写入领域维
    # 返回推导结果供幂等写入
    return domains, tasks  # 返回领域维与任务维


def backfill_single(db: Session, iid: int) -> dict:  # 单实例回填（新入库链路调用）
    """为一个新提升的实例补齐领域维与任务维，返回写入维度数。"""
    # 读取实例主标签与英文原文；不存在或已删除则跳过
    row = db.execute(text(  # 读取实例主标签
        "SELECT label, label_en FROM instance WHERE id=:i AND deleted_at IS NULL"), {"i": iid}  # 有效实例
    ).first()  # 取得单行
    if not row:  # 实例不存在或已删除
        return {"domains": 0, "tasks": 0}  # 不处理
    # 读取挂接本体的 data_group
    node_groups = [r[0] for r in db.execute(text(  # 读取本体数据组
        "SELECT DISTINCT o.data_group FROM instance_node_link l "
        "JOIN ontology_node o ON o.id=l.ontology_node_id WHERE l.instance_id=:i"), {"i": iid}  # 实例挂接
    ).all()]  # 取得数据组
    # 读取挂接本体的中英标签
    node_labels = [r[0] for r in db.execute(text(  # 读取本体标签
        "SELECT DISTINCT COALESCE(o.label_en, o.label_zh, '') FROM instance_node_link l "
        "JOIN ontology_node o ON o.id=l.ontology_node_id WHERE l.instance_id=:i"), {"i": iid}  # 实例挂接
    ).all()]  # 取得标签
    # 读取关联证据段落
    para_texts = [r[0] for r in db.execute(text(  # 读取证据段落
        "SELECT p.text FROM instance_evidence ie JOIN evidence e ON e.id=ie.evidence_id "
        "JOIN paragraph p ON p.id=e.paragraph_id WHERE ie.instance_id=:i"), {"i": iid}  # 实例证据
    ).all()]  # 取得段落
    # 加载权威任务索引并确定性推导
    index, groups = _task_index(db)  # 加载权威任务索引
    domains, tasks = _dimensions_for(  # 确定性推导维度
        db, iid, str(row[0] or ""), str(row[1] or ""), node_groups, node_labels,
        para_texts, index, groups)
    # 幂等写入领域维与任务维
    for d in domains:  # 写入领域维
        db.execute(text("INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"),
                   {"i": iid, "d": d})  # 幂等写入
    for t in tasks:  # 写入任务维
        db.execute(text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),
                   {"i": iid, "t": t})  # 幂等写入
    # 返回写入数量，由调用方提交事务
    return {"domains": len(domains), "tasks": len(tasks)}  # 返回写入数量


def backfill_all(db: Session) -> dict:  # 存量实例批量回填
    """对全部有效实例批量补齐领域维与任务维，返回覆盖统计。"""
    # 一次加载任务索引与全部证据文本，避免 N+1 查询
    index, groups = _task_index(db)  # 加载权威任务索引
    ev = _evidence_for(db)  # 批量加载证据文本
    # 批量加载全部有效实例及其挂接本体信息
    rows = db.execute(text(  # 加载全部有效实例
        "SELECT i.id, COALESCE(i.label,''), COALESCE(i.label_en,''), "
        "GROUP_CONCAT(DISTINCT o.data_group), GROUP_CONCAT(DISTINCT COALESCE(o.label_en, o.label_zh, '')) "
        "FROM instance i "
        "LEFT JOIN instance_node_link l ON l.instance_id=i.id "
        "LEFT JOIN ontology_node o ON o.id=l.ontology_node_id "
        "WHERE i.deleted_at IS NULL GROUP BY i.id"  # 仅有效实例
    )).all()  # 取得实例清单
    # 累计新增维度行数
    dom_added, task_added = 0, 0  # 新增计数
    for iid, label, label_en, dg, nl in rows:  # 逐实例处理
        iid = int(iid)  # 转成整数
        # GROUP_CONCAT 结果按逗号拆回列表
        node_groups = [x for x in str(dg or "").split(",") if x]  # 拆分数据组
        node_labels = [x for x in str(nl or "").split(",") if x]  # 拆分本体标签
        # 确定性推导该实例的两个维度
        domains, tasks = _dimensions_for(  # 推导维度
            db, iid, str(label), str(label_en), node_groups, node_labels,
            ev.get(iid, []), index, groups)
        # 幂等写入领域维
        for d in domains:  # 写入领域维
            r = db.execute(text("INSERT OR IGNORE INTO instance_domain(instance_id,domain_group) VALUES(:i,:d)"),
                           {"i": iid, "d": d})  # 幂等写入
            dom_added += r.rowcount  # 累计新增
        # 幂等写入任务维
        for t in tasks:  # 写入任务维
            r = db.execute(text("INSERT OR IGNORE INTO instance_task(instance_id,task_code) VALUES(:i,:t)"),
                           {"i": iid, "t": t})  # 幂等写入
            task_added += r.rowcount  # 累计新增
    # 提交并按四维完整口径统计覆盖率
    db.commit()  # 原子提交
    complete = db.execute(text(  # 统计四维归属完整实例数
        "SELECT COUNT(*) FROM instance i WHERE i.deleted_at IS NULL "
        "AND EXISTS(SELECT 1 FROM instance_node_link WHERE instance_id=i.id) "
        "AND EXISTS(SELECT 1 FROM instance_view WHERE instance_id=i.id) "
        "AND EXISTS(SELECT 1 FROM instance_domain WHERE instance_id=i.id) "
        "AND EXISTS(SELECT 1 FROM instance_task WHERE instance_id=i.id)"  # 四维完整口径
    )).scalar_one()  # 取得完整数
    # 返回回填统计与最终覆盖率
    return {"total": len(rows), "domainsAdded": dom_added, "tasksAdded": task_added,
            "complete": int(complete), "rate": round(int(complete) / max(len(rows), 1), 4)}  # 返回统计

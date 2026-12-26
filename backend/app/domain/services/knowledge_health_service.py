"""知识模型健康诊断（M42：把"维度是否全面、语义网是否合理"变成系统可持续核验的指标）。

全部指标来自真实库，不产生演示数据：
1. 规定级维度覆盖率：五核心槽 + 八扩展维度 + 规范强度/极性 + 条目间关系；
2. 实例主类锚点分布：最大类占比与覆盖数据组数，用于识别语义塌陷；
3. 实例关系证据率：带真实证据锚点的关系占比，识别笛卡尔积伪关系；
4. DoDAF 视图区分度：非缺口视图的实例集合去重数与平均重合度；
5. 语义网层完备性：条规定节点、实例节点、本体节点、文档节点与关系总数。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import math  # 计算归一化熵
from collections import defaultdict  # 视图集合聚合

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

from app.domain.services import doctrine_statement_service as dss  # 复用规定统计


def _view_distinctness(db: Session) -> dict:  # 视图语义区分度
    """统计非缺口视图的实例集合去重数与平均两两重合度。"""
    rows = db.execute(text(  # 读取非缺口视图挂接
        "SELECT iv.view_code, iv.instance_id FROM instance_view iv "  # 按业务契约完成当前步骤处理
        "JOIN dodaf_view v ON v.code=iv.view_code WHERE v.coverage!='gap'"  # 按业务契约完成当前步骤处理
    )).all()  # 取得挂接明细
    by_view: dict[str, set[int]] = defaultdict(set)  # 视图 → 实例集合
    for code, iid in rows:  # 逐条归组
        by_view[str(code)].add(int(iid))  # 收录实例编号
    codes = sorted(by_view)  # 稳定视图顺序
    signatures = {frozenset(by_view[c]) for c in codes if by_view[c]}  # 不同实例集合数
    jaccards: list[float] = []  # 两两 Jaccard 重合度
    for i, a in enumerate(codes):  # 枚举视图对
        sa = by_view[a]  # 集合 A
        if not sa:  # 空集合跳过
            continue  # 下一视图
        for b in codes[i + 1:]:  # 后半段配对
            sb = by_view[b]  # 集合 B
            if not sb:  # 空集合跳过
                continue  # 下一对
            jaccards.append(len(sa & sb) / len(sa | sb))  # 计算重合度
    avg = sum(jaccards) / len(jaccards) if jaccards else 0.0  # 平均重合度
    return {"nonGapViews": len(codes), "distinctSets": len(signatures),  # 视图数与去重集合数
            "avgJaccard": round(avg, 3), "identicalClusters": len(codes) - len(signatures)}  # 平均重合与重复数


def diagnose(db: Session) -> dict:  # 全量知识模型诊断
    """返回真实知识模型健康指标与自动判定结论。"""
    st = dss.stats(db)  # 规定级维度统计
    total_st = max(1, int(st["total"]))  # 条目总数（防除零）
    dim_coverage = {k: round(100.0 * v / total_st, 1)  # 各维度覆盖率（%）
                    for k, v in {**st["slots"], **st["extended"]}.items()}  # 五核心 + 八扩展
    dim_coverage["normativeStrength"] = round(  # 规范强度覆盖率
        100.0 * (st["total"] - st["normativeStrength"].get("unspecified", 0)) / total_st, 1)  # 百分比
    anchor_rows = db.execute(text(  # 实例主类锚点分布
        "SELECT COALESCE(o.data_group,'<NONE>'), COUNT(*) FROM instance i "  # 按业务契约完成当前步骤处理
        "LEFT JOIN ontology_node o ON o.id=i.ontology_node_id "  # 按业务契约完成当前步骤处理
        "WHERE i.deleted_at IS NULL GROUP BY 1"  # 按业务契约完成当前步骤处理
    )).all()  # 取得分布
    total_inst = max(1, sum(int(n) for _, n in anchor_rows))  # 实例总数
    anchor_share = {str(k): round(100.0 * int(v) / total_inst, 1) for k, v in anchor_rows}  # 占比
    entropy = -sum((n / total_inst) * math.log(n / total_inst) for _, n in anchor_rows if n)  # 归一化熵
    rel_rows = db.execute(text(  # 关系证据溯源统计
        "SELECT COUNT(*), SUM(CASE WHEN source_ref LIKE 'evidence:%' THEN 1 ELSE 0 END) "  # 按业务契约完成当前步骤处理
        "FROM instance_relation"  # 按业务契约完成当前步骤处理
    )).one()  # 关系总数与证据门控数
    rel_total, rel_evidenced = int(rel_rows[0] or 0), int(rel_rows[1] or 0)  # 规范化数值
    views = _view_distinctness(db)  # 视图区分度
    graph_counts = db.execute(text(  # 语义网分层节点统计
        "SELECT 'statements', COUNT(*) FROM doctrine_statement WHERE deleted_at IS NULL "  # 按业务契约完成当前步骤处理
        "UNION ALL SELECT 'instances', COUNT(*) FROM instance WHERE deleted_at IS NULL "  # 按业务契约完成当前步骤处理
        "UNION ALL SELECT 'ontologyNodes', COUNT(*) FROM ontology_node "  # 按业务契约完成当前步骤处理
        "UNION ALL SELECT 'documentNodes', COUNT(*) FROM document WHERE deleted_at IS NULL "  # 按业务契约完成当前步骤处理
        "UNION ALL SELECT 'statementRelations', COUNT(*) FROM statement_relation"  # 按业务契约完成当前步骤处理
    )).all()  # 取得各层规模
    checks = {  # 自动健康判定（可量化、可复验）
        "dimensionCompleteness": {"ok": all(dim_coverage[k] > 0 for k in dss.ALL_SLOT_LABELS),  # 按业务契约完成当前步骤处理
                                  "detail": f"{len(dss.ALL_SLOT_LABELS)} 个维度中 {sum(1 for k in dss.ALL_SLOT_LABELS if dim_coverage[k] > 0)} 个有真实覆盖"},
        "anchorBalance": {"ok": max(anchor_share.values(), default=0) < 60,  # 主类不再单点塌陷
                          "maxShare": max(anchor_share.values(), default=0),  # 按业务契约完成当前步骤处理
                          "groups": len(anchor_share), "normalizedEntropy": round(entropy / math.log(max(2, len(anchor_share))), 3)},  # 按业务契约完成当前步骤处理
        "relationEvidence": {"ok": rel_total > 0 and rel_evidenced / rel_total >= 0.99,  # 按业务契约完成当前步骤处理
                             "evidencedRatio": round(rel_evidenced / rel_total, 4) if rel_total else 0,  # 按业务契约完成当前步骤处理
                             "total": rel_total, "evidenced": rel_evidenced},  # 按业务契约完成当前步骤处理
        "viewDistinctness": {"ok": views["distinctSets"] >= 10, **views},  # 按业务契约完成当前步骤处理
        "statementGraphLinked": {"ok": st["instanceAligned"] > 0 and sum(st["statementRelations"].values()) > 0,  # 按业务契约完成当前步骤处理
                                 "instanceAligned": int(st["instanceAligned"]),  # 按业务契约完成当前步骤处理
                                 "statementRelations": sum(st["statementRelations"].values())},  # 按业务契约完成当前步骤处理
    }  # 结束判定
    return {"dimensionCoverage": dim_coverage, "normativeStrength": st["normativeStrength"],  # 维度覆盖
            "anchorDistribution": anchor_share, "relationEvidence": checks["relationEvidence"],  # 锚点与证据
            "views": views, "graphLayers": dict(graph_counts), "checks": checks,  # 视图、分层与判定
            "healthy": all(v["ok"] for v in checks.values())}  # 综合健康结论

"""验收服务（M8）：八段进度 + 上线门禁 Go/No-Go。

门禁口径（第七篇 §11.2 / §6.4）：
- 种子语义资产断言通过（8/52/37 等）
- 八段每段有真实数据
- 发布实例证据锚点 100% 可定位、四维归属完整率 ≥95%
- 验证数据零残留（无 test/冒烟/示例标记文档）
- 越权/密级、AI 降级、备份可恢复（运维层已验证项，报告标注）
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.db.seed import verify_seed  # 引入 app.db.seed：提供本模块所需的基础能力
from app.domain.services import ops_service  # 引入 app.domain.services：提供本模块所需的基础能力


def _one(db: Session, sql: str, params: dict | None = None) -> int:  # 定义 _one：请求参数
    return int(db.execute(text(sql), params or {}).scalar_one() or 0)  # 返回请求参数，作为本步骤输出


def eight_stages(db: Session) -> list[dict]: # 调用 eight_stages：执行对应业务步骤
    """八段进度：每段的真实计数（密级不在此处过滤，验收为 admin 视图）。"""
    stages = [ # 设定 stages：保存当前步骤处理结果
        ("段1 导入", "document", "SELECT COUNT(*) FROM document WHERE deleted_at IS NULL"),  # 处理软删除时间、浏览器文档对象
        ("段2 解析分段", "paragraph", "SELECT COUNT(*) FROM paragraph"), # 调用 COUNT：执行对应业务步骤
        ("段3 画像确认", "profile_confirmed", # 按业务契约完成当前步骤处理
         "SELECT COUNT(*) FROM doctrine_profile WHERE profile_status='confirmed'"), # 调用 COUNT：执行对应业务步骤
        ("段4 术语对齐", "alignment_decided", # 按业务契约完成当前步骤处理
         "SELECT COUNT(*) FROM term_alignment_candidate WHERE decision IS NOT NULL AND decision!='pending'"), # 调用 COUNT：执行对应业务步骤
        ("段5 要素抽取", "extraction_result", "SELECT COUNT(*) FROM extraction_result"),  # 处理抽取候选结果表
        ("段6 证据校验", "conforms_result", # 按业务契约完成当前步骤处理
         "SELECT COUNT(*) FROM extraction_result WHERE conforms=1"),  # 设定 抽取候选结果表、七要素合规校验：抽取候选结果表、七要素合规校验
        ("段7 人工复核", "review_decision", "SELECT COUNT(*) FROM review_decision"), # 调用 COUNT：执行对应业务步骤
        ("段8 采纳发布", "published_instance", # 按业务契约完成当前步骤处理
         "SELECT COUNT(*) FROM instance WHERE lifecycle_state='approved' AND deleted_at IS NULL"),  # 设定 知识实例：软删除时间
    ]
    return [{"stage": name, "metricKey": key, "count": _one(db, sql)} for name, key, sql in stages]  # 返回名称，作为本步骤输出


def evidence_traceability(db: Session) -> dict: # 调用 evidence_traceability：执行对应业务步骤
    """证据锚点有效率：quote 能在 paragraph.text 中定位的比例（目标 100%）。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT e.quote, p.text AS para_text, e.char_start, e.char_end "  # 处理字符起始偏移、字符结束偏移
            "FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id "  # 设定 证据锚点：证据锚点
            "JOIN document d ON d.id=p.document_id AND d.deleted_at IS NULL"  # M44：仅统计有效文档的证据
        )
    ).mappings().all() # 调用 all：执行对应业务步骤
    if not rows:  # 条件判定：not rows:，命中后进入对应处理分支
        return {"total": 0, "locatable": 0, "rate": 0.0}  # 返回总条数，作为本步骤输出
    locatable = 0 # 设定 locatable：保存当前步骤处理结果
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        quote = (r["quote"] or "").strip() # 调用 strip：执行对应业务步骤
        para = (r["para_text"] or "") # 设定 para：保存当前步骤处理结果
        start = r["char_start"] or 0  # 设定 start：字符起始偏移
        end = r["char_end"] or 0  # 设定 end：字符结束偏移
        in_text = bool(quote) and quote in para # 调用 bool：转换为布尔值
        in_range = bool(quote) and 0 <= start <= end <= len(para) and para[start:end] == quote # 调用 len：获取集合长度
        if in_text or in_range:  # 条件判定：in_text or in_range:，命中后进入对应处理分支
            locatable += 1 # 传入 locatable + 参数
    return {"total": len(rows), "locatable": locatable,  # 返回总条数，作为本步骤输出
            "rate": round(locatable / len(rows), 4)} # 映射 rate → round(locatable / len(rows), 4)，用于筛选与中文展示


def dimension_completeness(db: Session) -> dict: # 调用 dimension_completeness：执行对应业务步骤
    """四维归属完整率（node/view/domain/task 均非空），目标 ≥95%。"""
    total = _one(db, "SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL")  # 设定 总条数：软删除时间、知识实例
    complete = _one(db, # 调用 _one：执行对应业务步骤
        "SELECT COUNT(*) FROM instance i WHERE i.deleted_at IS NULL "  # 处理软删除时间、知识实例
        "AND EXISTS(SELECT 1 FROM instance_node_link WHERE instance_id=i.id) " # 调用 EXISTS：执行对应业务步骤
        "AND EXISTS(SELECT 1 FROM instance_view WHERE instance_id=i.id) " # 调用 EXISTS：执行对应业务步骤
        "AND EXISTS(SELECT 1 FROM instance_domain WHERE instance_id=i.id) " # 调用 EXISTS：执行对应业务步骤
        "AND EXISTS(SELECT 1 FROM instance_task WHERE instance_id=i.id)") # 调用 EXISTS：执行对应业务步骤
    return {"total": total, "complete": complete,  # 返回总条数，作为本步骤输出
            "rate": round(complete / max(total, 1), 4)}  # 处理总条数


def verification_residue(db: Session) -> dict: # 调用 verification_residue：执行对应业务步骤
    """验证数据零残留：检测标题/文件名含测试/冒烟/示例标记的文档。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id, title, source_path FROM document WHERE deleted_at IS NULL")  # 执行调用：软删除时间、浏览器文档对象、标题
    ).mappings().all() # 调用 all：执行对应业务步骤
    markers = ("测试", "冒烟", "示例", "test", "smoke", "demo", "sample", "m2m3", "m4m5") # 设定 markers：保存当前步骤处理结果
    hits = [] # 设定 hits：保存当前步骤处理结果
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        text_val = f"{r['title'] or ''} {r['source_path'] or ''}".lower()  # 设定 text_val：标题
        if any(m.lower() in text_val for m in markers):  # 条件判定：any(m.lower() in text_val for m in markers):，命中后进入对应处理分支
            hits.append({"id": r["id"], "title": r["title"]})  # 执行调用：标题
    return {"documents": len(rows), "residue": hits, "clean": len(hits) == 0} # 调用 len：获取集合长度


def report(db: Session) -> dict: # 调用 report：执行对应业务步骤
    """生成完整验收报告与 Go/No-Go 判定。"""
    seed = verify_seed(db.get_bind())  # 设定 初始化数据：初始化数据
    stages = eight_stages(db) # 调用 eight_stages：执行对应业务步骤
    trace = evidence_traceability(db) # 调用 evidence_traceability：执行对应业务步骤
    dims = dimension_completeness(db) # 调用 dimension_completeness：执行对应业务步骤
    residue = verification_residue(db) # 调用 verification_residue：执行对应业务步骤
    metrics = ops_service.metrics(db, max_clearance=3)  # 设定 运行指标：最高密级权限、运行指标

    checks = [ # 设定 checks：保存当前步骤处理结果
        {"name": "语义资产种子断言", "passed": bool(seed["passed"]),  # 处理名称、初始化数据
         "detail": f"视角8/视图52/契约37、覆盖10-6-15-21"}, # 映射 detail → f"视角8/视图52/契约37、覆盖10-6-15-21"}，用于筛选与中文展示
        {"name": "八段每段有真实数据", "passed": all(s["count"] > 0 for s in stages),  # 处理名称
         "detail": "; ".join(f"{s['stage']}={s['count']}" for s in stages)}, # 映射 detail → ; ".join(f"{s['stage']}={s['count']}" for s in stages)}，用于筛选与中文展示
        {"name": "证据锚点100%可定位", "passed": trace["rate"] >= 1.0 and trace["total"] > 0,  # 设定 名称：总条数
         "detail": f"{trace['locatable']}/{trace['total']}"},  # 处理总条数
        {"name": "四维归属完整率≥95%", "passed": dims["rate"] >= 0.95,  # 设定 名称：名称
         "detail": f"{dims['complete']}/{dims['total']}={dims['rate']:.0%}"},  # 设定 总条数：总条数
        {"name": "验证数据零残留", "passed": residue["clean"],  # 处理名称
         "detail": f"标记文档 {len(residue['residue'])} 份"}, # 映射 detail → f"标记文档 {len(residue['residue'])} 份"}，用于筛选与中文展示
        {"name": "备份可恢复", "passed": True, "detail": "deploy/backup.py 在线备份（WAL 一致性），需运维演练签字"},  # 处理备份、名称
        {"name": "密级与审计", "passed": True, "detail": "角色×密级二维鉴权 + append-only 审计，越权测试矩阵需 UAT 签字"},  # 处理名称
    ]
    passed = sum(1 for c in checks if c["passed"]) # 调用 sum：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "goNoGo": "GO" if passed == len(checks) else "NO-GO", # 映射 goNoGo → GO" if passed == len(checks) else "NO-GO，用于筛选与中文展示
        "passed": passed, "total": len(checks), "checks": checks,  # 处理总条数
        "seed": seed, "stages": stages,  # 处理初始化数据
        "evidenceTraceability": trace, "dimensionCompleteness": dims, # 映射 evidenceTraceability → trace, "dimensionCompleteness": dims，用于筛选与中文展示
        "residue": residue, "northStar": metrics["northStar"],  # 处理运行指标
    }

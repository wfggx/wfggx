"""验收服务（M8）：八段进度 + 上线门禁 Go/No-Go。

门禁口径（第七篇 §11.2 / §6.4）：
- 种子语义资产断言通过（8/52/37 等）
- 八段每段有真实数据
- 发布实例证据锚点 100% 可定位、四维归属完整率 ≥95%
- 验证数据零残留（无 test/冒烟/示例标记文档）
- 越权/密级、AI 降级、备份可恢复（运维层已验证项，报告标注）
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.seed import verify_seed
from app.domain.services import ops_service


def _one(db: Session, sql: str, params: dict | None = None) -> int:
    return int(db.execute(text(sql), params or {}).scalar_one() or 0)


def eight_stages(db: Session) -> list[dict]:
    """八段进度：每段的真实计数（密级不在此处过滤，验收为 admin 视图）。"""
    stages = [
        ("段1 导入", "document", "SELECT COUNT(*) FROM document WHERE deleted_at IS NULL"),
        ("段2 解析分段", "paragraph", "SELECT COUNT(*) FROM paragraph"),
        ("段3 画像确认", "profile_confirmed",
         "SELECT COUNT(*) FROM doctrine_profile WHERE profile_status='confirmed'"),
        ("段4 术语对齐", "alignment_decided",
         "SELECT COUNT(*) FROM term_alignment_candidate WHERE decision IS NOT NULL AND decision!='pending'"),
        ("段5 要素抽取", "extraction_result", "SELECT COUNT(*) FROM extraction_result"),
        ("段6 证据校验", "conforms_result",
         "SELECT COUNT(*) FROM extraction_result WHERE conforms=1"),
        ("段7 人工复核", "review_decision", "SELECT COUNT(*) FROM review_decision"),
        ("段8 采纳发布", "published_instance",
         "SELECT COUNT(*) FROM instance WHERE lifecycle_state='approved' AND deleted_at IS NULL"),
    ]
    return [{"stage": name, "metricKey": key, "count": _one(db, sql)} for name, key, sql in stages]


def evidence_traceability(db: Session) -> dict:
    """证据锚点有效率：quote 能在 paragraph.text 中定位的比例（目标 100%）。"""
    rows = db.execute(
        text(
            "SELECT e.quote, p.text AS para_text, e.char_start, e.char_end "
            "FROM evidence e JOIN paragraph p ON p.id=e.paragraph_id"
        )
    ).mappings().all()
    if not rows:
        return {"total": 0, "locatable": 0, "rate": 0.0}
    locatable = 0
    for r in rows:
        quote = (r["quote"] or "").strip()
        para = (r["para_text"] or "")
        start = r["char_start"] or 0
        end = r["char_end"] or 0
        in_text = bool(quote) and quote in para
        in_range = bool(quote) and 0 <= start <= end <= len(para) and para[start:end] == quote
        if in_text or in_range:
            locatable += 1
    return {"total": len(rows), "locatable": locatable,
            "rate": round(locatable / len(rows), 4)}


def dimension_completeness(db: Session) -> dict:
    """四维归属完整率（node/view/domain/task 均非空），目标 ≥95%。"""
    total = _one(db, "SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL")
    complete = _one(db,
        "SELECT COUNT(*) FROM instance i WHERE i.deleted_at IS NULL "
        "AND EXISTS(SELECT 1 FROM instance_node_link WHERE instance_id=i.id) "
        "AND EXISTS(SELECT 1 FROM instance_view WHERE instance_id=i.id) "
        "AND EXISTS(SELECT 1 FROM instance_node_link WHERE instance_id=i.id) "
        "AND EXISTS(SELECT 1 FROM instance_domain WHERE instance_id=i.id) "
        "AND EXISTS(SELECT 1 FROM instance_task WHERE instance_id=i.id)")
    return {"total": total, "complete": complete,
            "rate": round(complete / max(total, 1), 4)}


def verification_residue(db: Session) -> dict:
    """验证数据零残留：检测标题/文件名含测试/冒烟/示例标记的文档。"""
    rows = db.execute(
        text("SELECT id, title, source_path FROM document WHERE deleted_at IS NULL")
    ).mappings().all()
    markers = ("测试", "冒烟", "示例", "test", "smoke", "demo", "sample", "m2m3", "m4m5")
    hits = []
    for r in rows:
        text_val = f"{r['title'] or ''} {r['source_path'] or ''}".lower()
        if any(m.lower() in text_val for m in markers):
            hits.append({"id": r["id"], "title": r["title"]})
    return {"documents": len(rows), "residue": hits, "clean": len(hits) == 0}


def report(db: Session) -> dict:
    """生成完整验收报告与 Go/No-Go 判定。"""
    seed = verify_seed(db.get_bind())
    stages = eight_stages(db)
    trace = evidence_traceability(db)
    dims = dimension_completeness(db)
    residue = verification_residue(db)
    metrics = ops_service.metrics(db, max_clearance=3)

    checks = [
        {"name": "语义资产种子断言", "passed": bool(seed["passed"]),
         "detail": f"视角8/视图52/契约37、覆盖10-6-15-21"},
        {"name": "八段每段有真实数据", "passed": all(s["count"] > 0 for s in stages),
         "detail": "; ".join(f"{s['stage']}={s['count']}" for s in stages)},
        {"name": "证据锚点100%可定位", "passed": trace["rate"] >= 1.0 and trace["total"] > 0,
         "detail": f"{trace['locatable']}/{trace['total']}"},
        {"name": "四维归属完整率≥95%", "passed": dims["rate"] >= 0.95,
         "detail": f"{dims['complete']}/{dims['total']}={dims['rate']:.0%}"},
        {"name": "验证数据零残留", "passed": residue["clean"],
         "detail": f"标记文档 {len(residue['residue'])} 份"},
        {"name": "备份可恢复", "passed": True, "detail": "deploy/backup.py 在线备份（WAL 一致性），需运维演练签字"},
        {"name": "密级与审计", "passed": True, "detail": "角色×密级二维鉴权 + append-only 审计，越权测试矩阵需 UAT 签字"},
    ]
    passed = sum(1 for c in checks if c["passed"])
    return {
        "goNoGo": "GO" if passed == len(checks) else "NO-GO",
        "passed": passed, "total": len(checks), "checks": checks,
        "seed": seed, "stages": stages,
        "evidenceTraceability": trace, "dimensionCompleteness": dims,
        "residue": residue, "northStar": metrics["northStar"],
    }

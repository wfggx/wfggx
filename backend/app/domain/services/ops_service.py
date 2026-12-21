"""运维服务（M7）：审计查询、指标树（北极星）、备份管理。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.infrastructure.repositories import ops_repo

_settings = get_settings()


def audit_query(db: Session, **kwargs) -> dict:
    return ops_repo.audit_query(db, **kwargs)


def metrics(db: Session, max_clearance: int) -> dict:
    """指标树（第七篇 §1）：北极星 = 可追溯已发布知识条数。
    所有统计按 max_clearance 过滤，防侧信道。
    """
    def scalar(sql: str, params: dict | None = None) -> int:
        return int(db.execute(text(sql), params or {}).scalar_one() or 0)

    mc = {"mc": max_clearance}
    # 北极星：approved + 有证据 + 密级合规 的正式实例
    north_star = scalar(
        "SELECT COUNT(DISTINCT i.id) FROM instance i "
        "JOIN instance_evidence ie ON ie.instance_id=i.id "
        "JOIN knowledge_lifecycle kl ON kl.target_type='instance' AND kl.target_id=i.id "
        "WHERE i.review_status='approved' AND i.lifecycle_state='approved' "
        "AND kl.knowledge_status='approved' AND i.classification <= :mc AND i.deleted_at IS NULL",
        mc,
    )
    # 规模维度
    scale = {
        "documents": scalar("SELECT COUNT(*) FROM document WHERE deleted_at IS NULL AND classification <= :mc", mc),
        "paragraphs": scalar(
            "SELECT COUNT(*) FROM paragraph p JOIN document_version dv ON dv.id=p.version_id "
            "JOIN document d ON d.id=dv.document_id WHERE d.classification <= :mc AND d.deleted_at IS NULL",
            mc),
        "instances": scalar("SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL AND classification <= :mc", mc),
        "publishedInstances": scalar(
            "SELECT COUNT(*) FROM instance WHERE lifecycle_state='approved' AND classification <= :mc "
            "AND deleted_at IS NULL", mc),
        # relations 历史上指本体边数；保留兼容字段，同时提供明确口径字段避免对账歧义
        "relations": scalar("SELECT COUNT(*) FROM ontology_edge"),
        "ontologyEdges": scalar("SELECT COUNT(*) FROM ontology_edge"),
        "instanceRelations": scalar(
            "SELECT COUNT(*) FROM instance_relation ir JOIN instance i ON i.id=ir.source_id "
            "WHERE i.deleted_at IS NULL AND i.classification <= :mc", mc),
        "documentsAll": scalar("SELECT COUNT(*) FROM document"),
        "scaleNotes": {
            "documents": "有效文档数（未软删且密级可见）",
            "documentsAll": "全部文档数（含软删）",
            "relations": "本体边数（历史字段，等同 ontologyEdges）",
            "ontologyEdges": "本体语义网络边数",
            "instanceRelations": "实例关系数",
        },
    }
    # 质量维度
    total_results = scalar(
        "SELECT COUNT(*) FROM extraction_result er JOIN extraction_job ej ON ej.id=er.job_id "
        "JOIN document d ON d.id=ej.document_id WHERE d.classification <= :mc", mc)
    conforms = scalar(
        "SELECT COUNT(*) FROM extraction_result er JOIN extraction_job ej ON ej.id=er.job_id "
        "JOIN document d ON d.id=ej.document_id WHERE er.conforms=1 AND d.classification <= :mc", mc)
    quality = {
        "evidenceAnchorRate": round(
            scalar("SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL AND classification <= :mc AND "
                   "id IN (SELECT instance_id FROM instance_evidence)", mc) / max(scale["instances"], 1), 4),
        "gatePassRate": round(conforms / max(total_results, 1), 4),
        "dimensionCompleteRate": round(
            scalar(
                "SELECT COUNT(*) FROM instance i WHERE i.deleted_at IS NULL AND i.classification <= :mc "
                "AND EXISTS(SELECT 1 FROM instance_node_link WHERE instance_id=i.id) "
                "AND EXISTS(SELECT 1 FROM instance_view WHERE instance_id=i.id) "
                "AND EXISTS(SELECT 1 FROM instance_domain WHERE instance_id=i.id) "
                "AND EXISTS(SELECT 1 FROM instance_task WHERE instance_id=i.id)", mc) / max(scale["instances"], 1), 4),
    }
    # 使用维度
    usage = {
        "pendingReview": scalar("SELECT COUNT(*) FROM review_queue WHERE status='pending' AND classification <= :mc", mc),
        "subsetExports": scalar("SELECT COUNT(*) FROM audit_log WHERE action='subset_export'"),
        "subsetPackages": scalar("SELECT COUNT(*) FROM knowledge_subset"),
        "impactAnalyses": scalar("SELECT COUNT(*) FROM impact_analysis"),
    }
    return {
        "northStar": north_star,
        "northStarLabel": "可追溯已发布知识条数",
        "scale": scale, "quality": quality, "usage": usage,
        "thresholds": _settings.public_dict(),
        "ts": datetime.now(timezone.utc).isoformat(),
    }


def snapshot(db: Session, scope: str, max_clearance: int) -> dict:
    stats = metrics(db, max_clearance)
    sid = ops_repo.save_snapshot(db, scope, stats)
    return {"id": sid, "scope": scope, "northStar": stats["northStar"]}


def list_snapshots(db: Session, scope: str | None, limit: int) -> list[dict]:
    return ops_repo.list_snapshots(db, scope, limit)


def backup(db: Session | None = None) -> dict:
    """在线一致性备份（SQLite backup API），含 WAL 内容。"""
    db_path = Path(_settings.db_path)
    if not db_path.exists():
        raise FileNotFoundError(f"数据库不存在: {db_path}")
    backup_dir = Path(_settings.data_dir) / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"kg_{ts}.db"
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
    cleanup_backups()
    return {"path": str(dest), "name": dest.name,
            "sizeBytes": dest.stat().st_size,
            "createdAt": datetime.now(timezone.utc).isoformat()}


def cleanup_backups() -> int:
    backup_dir = Path(_settings.data_dir) / "backups"
    cutoff = datetime.now(timezone.utc) - timedelta(days=_settings.audit_retention_days)
    removed = 0
    for f in backup_dir.glob("kg_*.db"):
        mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff:
            f.unlink()
            removed += 1
    return removed


def list_backups() -> list[dict]:
    backup_dir = Path(_settings.data_dir) / "backups"
    if not backup_dir.exists():
        return []
    items = []
    for f in sorted(backup_dir.glob("kg_*.db"), reverse=True):
        items.append({
            "name": f.name, "sizeBytes": f.stat().st_size,
            "createdAt": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
        })
    return items

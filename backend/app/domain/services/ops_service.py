"""运维服务（M7）：审计查询、指标树（北极星）、备份管理。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import sqlite3  # 引入 sqlite3：提供本模块所需的基础能力
from datetime import datetime, timedelta, timezone  # 引入 datetime：提供本模块所需的基础能力
from pathlib import Path  # 引入 pathlib：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.infrastructure.repositories import ops_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）


def audit_query(db: Session, **kwargs) -> dict: # 调用 audit_query：执行对应业务步骤
    return ops_repo.audit_query(db, **kwargs) # 调用 audit_query：执行对应业务步骤


def metrics(db: Session, max_clearance: int) -> dict:  # 定义 metrics：最高密级权限、运行指标
    """指标树（第七篇 §1）：北极星 = 可追溯已发布知识条数。
    所有统计按 max_clearance 过滤，防侧信道。
    """
    def scalar(sql: str, params: dict | None = None) -> int:  # 定义 scalar：请求参数
        return int(db.execute(text(sql), params or {}).scalar_one() or 0)  # 返回请求参数，作为本步骤输出

    mc = {"mc": max_clearance}  # 设定 mc：最高密级权限
    # 北极星：approved + 有证据 + 密级合规 的正式实例
    north_star = scalar(
        "SELECT COUNT(DISTINCT i.id) FROM instance i "  # 处理知识实例
        "JOIN instance_evidence ie ON ie.instance_id=i.id " # 传入或设定 对应字段：按业务契约赋值
        "JOIN knowledge_lifecycle kl ON kl.target_type='instance' AND kl.target_id=i.id " # 传入或设定 对应字段：关系终点、知识实例
        "WHERE i.review_status='approved' AND i.lifecycle_state='approved' "  # 设定 复核状态：复核状态
        "AND kl.knowledge_status='approved' AND i.classification <= :mc AND i.deleted_at IS NULL", # 传入或设定 对应字段：密级、软删除时间
        mc,  # 处理mc,
    )
    # 规模维度
    scale = {
        "documents": scalar("SELECT COUNT(*) FROM document WHERE deleted_at IS NULL AND classification <= :mc", mc),  # 设定 密级、软删除时间：密级、软删除时间
        "paragraphs": scalar( # 映射 paragraphs → scalar(，用于筛选与中文展示
            "SELECT COUNT(*) FROM paragraph p JOIN document_version dv ON dv.id=p.version_id "  # 设定 文档版本表：版本归属
            "JOIN document d ON d.id=dv.document_id WHERE d.classification <= :mc AND d.deleted_at IS NULL",  # 设定 浏览器文档对象：密级、文档归属、软删除时间
            mc),  # 处理mc),
        "instances": scalar("SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL AND classification <= :mc", mc),  # 设定 密级、软删除时间：密级、软删除时间
        "publishedInstances": scalar( # 映射 publishedInstances → scalar(，用于筛选与中文展示
            "SELECT COUNT(*) FROM instance WHERE lifecycle_state='approved' AND classification <= :mc "  # 设定 知识实例：密级
            "AND deleted_at IS NULL", mc),  # 处理软删除时间
        # relations 历史上指本体边数；保留兼容字段，同时提供明确口径字段避免对账歧义
        "relations": scalar("SELECT COUNT(*) FROM ontology_edge"),
        "ontologyEdges": scalar("SELECT COUNT(*) FROM ontology_edge"),  # 处理本体边表、本体边总数
        "instanceRelations": scalar(  # 处理实例关系总数
            "SELECT COUNT(*) FROM instance_relation ir JOIN instance i ON i.id=ir.source_id "  # 设定 实例关系表、知识实例：关系起点
            "WHERE i.deleted_at IS NULL AND i.classification <= :mc", mc),  # 设定 密级、软删除时间：密级、软删除时间
        "documentsAll": scalar("SELECT COUNT(*) FROM document"),  # 处理全量文档数、浏览器文档对象
        "scaleNotes": {  # 处理规模口径说明
            "documents": "有效文档数（未软删且密级可见）", # 映射 documents → 有效文档数（未软删且密级可见），用于筛选与中文展示
            "documentsAll": "全部文档数（含软删）",  # 处理全量文档数
            "relations": "本体边数（历史字段，等同 ontologyEdges）",  # 处理本体边总数
            "ontologyEdges": "本体语义网络边数",  # 处理本体边总数
            "instanceRelations": "实例关系数",  # 处理实例关系总数
        },
    }
    # 质量维度
    total_results = scalar(
        "SELECT COUNT(*) FROM extraction_result er JOIN extraction_job ej ON ej.id=er.job_id "  # 设定 抽取候选结果表、抽取任务表：抽取候选结果表、抽取任务表
        "JOIN document d ON d.id=ej.document_id WHERE d.classification <= :mc", mc)  # 设定 浏览器文档对象：密级、文档归属
    conforms = scalar(  # 设定 七要素合规校验：七要素合规校验
        "SELECT COUNT(*) FROM extraction_result er JOIN extraction_job ej ON ej.id=er.job_id "  # 设定 抽取候选结果表、抽取任务表：抽取候选结果表、抽取任务表
        "JOIN document d ON d.id=ej.document_id WHERE er.conforms=1 AND d.classification <= :mc", mc)  # 设定 浏览器文档对象：密级、文档归属、七要素合规校验
    quality = { # 设定 quality：保存当前步骤处理结果
        "evidenceAnchorRate": round( # 映射 evidenceAnchorRate → round(，用于筛选与中文展示
            scalar("SELECT COUNT(*) FROM instance WHERE deleted_at IS NULL AND classification <= :mc AND "  # 设定 密级、软删除时间：密级、软删除时间
                   "id IN (SELECT instance_id FROM instance_evidence)", mc) / max(scale["instances"], 1), 4), # 调用 max：执行对应业务步骤
        "gatePassRate": round(conforms / max(total_results, 1), 4),  # 处理七要素合规校验
        "dimensionCompleteRate": round( # 映射 dimensionCompleteRate → round(，用于筛选与中文展示
            scalar(  # 处理scalar(
                "SELECT COUNT(*) FROM instance i WHERE i.deleted_at IS NULL AND i.classification <= :mc "  # 设定 密级、软删除时间：密级、软删除时间
                "AND EXISTS(SELECT 1 FROM instance_node_link WHERE instance_id=i.id) " # 调用 EXISTS：执行对应业务步骤
                "AND EXISTS(SELECT 1 FROM instance_view WHERE instance_id=i.id) " # 调用 EXISTS：执行对应业务步骤
                "AND EXISTS(SELECT 1 FROM instance_domain WHERE instance_id=i.id) " # 调用 EXISTS：执行对应业务步骤
                "AND EXISTS(SELECT 1 FROM instance_task WHERE instance_id=i.id)", mc) / max(scale["instances"], 1), 4), # 调用 max：执行对应业务步骤
    }
    # 使用维度
    usage = {
        "pendingReview": scalar("SELECT COUNT(*) FROM review_queue WHERE status='pending' AND classification <= :mc", mc),  # 设定 状态：密级
        "subsetExports": scalar("SELECT COUNT(*) FROM audit_log WHERE action='subset_export'"),  # 记录审计：审计日志表、动作要素
        "subsetPackages": scalar("SELECT COUNT(*) FROM knowledge_subset"), # 映射 subsetPackages → scalar("SELECT COUNT(*) FROM knowledge_subset")，用于筛选与中文展示
        "impactAnalyses": scalar("SELECT COUNT(*) FROM impact_analysis"), # 映射 impactAnalyses → scalar("SELECT COUNT(*) FROM impact_analysis")，用于筛选与中文展示
    }
    return { # 返回当前计算或渲染结果
        "northStar": north_star, # 映射 northStar → north_star，用于筛选与中文展示
        "northStarLabel": "可追溯已发布知识条数", # 映射 northStarLabel → 可追溯已发布知识条数，用于筛选与中文展示
        "scale": scale, "quality": quality, "usage": usage, # 映射 scale → scale, "quality": quality, "usage": usage，用于筛选与中文展示
        "thresholds": _settings.public_dict(), # 映射 thresholds → _settings.public_dict()，用于筛选与中文展示
        "ts": datetime.now(timezone.utc).isoformat(), # 映射 ts → datetime.now(timezone.utc).isoformat()，用于筛选与中文展示
    }


def snapshot(db: Session, scope: str, max_clearance: int) -> dict:  # 定义 snapshot：最高密级权限
    stats = metrics(db, max_clearance)  # 设定 stats：最高密级权限、运行指标
    sid = ops_repo.save_snapshot(db, scope, stats) # 调用 save_snapshot：执行对应业务步骤
    return {"id": sid, "scope": scope, "northStar": stats["northStar"]} # 返回当前计算或渲染结果


def list_snapshots(db: Session, scope: str | None, limit: int) -> list[dict]:  # 定义 list_snapshots：分页上限
    return ops_repo.list_snapshots(db, scope, limit)  # 返回分页上限，作为本步骤输出


def backup(db: Session | None = None) -> dict:  # 定义 backup：备份
    """在线一致性备份（SQLite backup API），含 WAL 内容。"""
    db_path = Path(_settings.db_path) # 调用 Path：执行对应业务步骤
    if not db_path.exists():  # 条件判定：not db_path.exists():，命中后进入对应处理分支
        raise FileNotFoundError(f"数据库不存在: {db_path}")  # 抛出异常：FileNotFoundError(f"数据库不存在: {db_path}")，中止当前流程并向上层传播
    backup_dir = Path(_settings.data_dir) / "backups" # 调用 Path：执行对应业务步骤
    backup_dir.mkdir(parents=True, exist_ok=True) # 调用 mkdir：确保目标目录存在
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") # 调用 strftime：执行对应业务步骤
    dest = backup_dir / f"kg_{ts}.db" # 设定 dest：保存当前步骤处理结果
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) # 调用 connect：执行对应业务步骤
    dst = sqlite3.connect(dest) # 调用 connect：执行对应业务步骤
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        src.backup(dst)  # 执行调用：备份
    finally:  # 执行收尾清理，确保资源释放与状态一致
        src.close() # 调用 close：执行对应业务步骤
        dst.close() # 调用 close：执行对应业务步骤
    cleanup_backups() # 调用 cleanup_backups：执行对应业务步骤
    return {"path": str(dest), "name": dest.name,  # 返回名称，作为本步骤输出
            "sizeBytes": dest.stat().st_size, # 映射 sizeBytes → dest.stat().st_size，用于筛选与中文展示
            "createdAt": datetime.now(timezone.utc).isoformat()} # 映射 createdAt → datetime.now(timezone.utc).isoformat()，用于筛选与中文展示


def cleanup_backups() -> int: # 调用 cleanup_backups：执行对应业务步骤
    backup_dir = Path(_settings.data_dir) / "backups" # 调用 Path：执行对应业务步骤
    cutoff = datetime.now(timezone.utc) - timedelta(days=_settings.audit_retention_days)  # 记录审计：留痕操作主体、前后值与密级
    removed = 0 # 设定 removed：保存当前步骤处理结果
    for f in backup_dir.glob("kg_*.db"):  # 遍历处理：f in backup_dir.glob("kg_*.db"):，逐项执行下方逻辑
        mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc) # 调用 stat：执行对应业务步骤
        if mtime < cutoff:  # 条件判定：mtime < cutoff:，命中后进入对应处理分支
            f.unlink() # 调用 unlink：执行对应业务步骤
            removed += 1 # 传入 removed + 参数
    return removed # 返回当前计算或渲染结果


def list_backups() -> list[dict]: # 调用 list_backups：执行对应业务步骤
    backup_dir = Path(_settings.data_dir) / "backups" # 调用 Path：执行对应业务步骤
    if not backup_dir.exists():  # 条件判定：not backup_dir.exists():，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    items = []  # 设定 数据条目：数据条目
    for f in sorted(backup_dir.glob("kg_*.db"), reverse=True):  # 遍历处理：f in sorted(backup_dir.glob("kg_*.db"), reve，逐项执行下方逻辑
        items.append({  # 处理数据条目
            "name": f.name, "sizeBytes": f.stat().st_size,  # 处理名称
            "createdAt": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(), # 映射 createdAt → datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat()，用于筛选与中文展示
        })
    return items  # 返回数据条目，作为本步骤输出

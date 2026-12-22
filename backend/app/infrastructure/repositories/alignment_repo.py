"""术语对齐仓储：term / term_alt_label / term_alignment_candidate 数据访问。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def load_term_dict(db: Session, max_clearance: int) -> tuple[list[dict], dict[str, list[dict]], dict[str, int]]:  # 定义 load_term_dict：最高密级权限
    """加载术语库：返回 (术语列表, 别名字面量→命中项, 归一key→term_id)。

    别名/缩写命中用于 synonym_acronym；canonical 中文主名与 label_en 英文别名
    命中均视为 existing（英文条令原文靠 label_en 才能命中）。全部 key 走
    term_match.normalize_key 归一，与抽取/对齐匹配规则保持一致。
    密级过滤在服务端强制（防止侧信道）。
    """
    from app.domain.services.term_match import normalize_key  # 引入 app.domain.services.term_match：提供本模块所需的基础能力

    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id, canonical, label_en, language, definition, domain, classification FROM term "  # 处理密级、权威定义、英文标签、领域来源、运行术语库
             "WHERE deleted_at IS NULL AND classification <= :mc ORDER BY id"),  # 设定 密级、软删除时间：密级、软删除时间
        {"mc": max_clearance},  # 处理最高密级权限
    ).mappings().all() # 调用 all：执行对应业务步骤
    terms = [dict(r) for r in rows] # 调用 dict：执行对应业务步骤
    canonical_map: dict[str, int] = {} # 接口入参 canonical_map，由调用方按契约传入
    for t in terms:  # 遍历处理：t in terms:，逐项执行下方逻辑
        ck = normalize_key(t["canonical"]) # 调用 normalize_key：执行对应业务步骤
        if ck:  # 条件判定：ck:，命中后进入对应处理分支
            canonical_map[ck] = t["id"] # 传入或设定 对应字段：按业务契约赋值
        # 英文别名入典：归一后与中文主名同指一个 term_id
        if t.get("label_en"):
            ek = normalize_key(t["label_en"])  # 设定 ek：英文标签
            if ek:  # 条件判定：ek:，命中后进入对应处理分支
                canonical_map.setdefault(ek, t["id"]) # 调用 setdefault：执行对应业务步骤
    alias_rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT a.term_id, a.label, a.label_type, t.canonical, t.classification "  # 处理密级、中文字段标签映射
             "FROM term_alt_label a JOIN term t ON t.id=a.term_id "  # 设定 术语别称表、运行术语库：术语别称表、运行术语库
             "WHERE t.deleted_at IS NULL AND t.classification <= :mc"),  # 设定 密级、软删除时间：密级、软删除时间
        {"mc": max_clearance},  # 处理最高密级权限
    ).mappings().all() # 调用 all：执行对应业务步骤
    alias_map: dict[str, list[dict]] = {} # 接口入参 alias_map，由调用方按契约传入
    for a in alias_rows:  # 遍历处理：a in alias_rows:，逐项执行下方逻辑
        key = normalize_key(a["label"])  # 设定 key：中文字段标签映射
        alias_map.setdefault(key, []).append({ # 调用 append：追加条目到集合
            "term_id": a["term_id"], "label": a["label"],  # 处理中文字段标签映射
            "label_type": a["label_type"], "canonical": a["canonical"], # 映射 label_type → a["label_type"], "canonical": a["canonical"]，用于筛选与中文展示
        })
    return terms, alias_map, canonical_map # 返回当前计算或渲染结果


def count_candidates(db: Session, version_id: int) -> int:  # 定义 count_candidates：版本归属
    return db.execute( # 调用 execute：执行数据库语句
        text("SELECT COUNT(*) FROM term_alignment_candidate WHERE version_id=:v"), {"v": version_id}  # 接收版本归属入参，供本步骤按该维度处理
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤


def insert_candidates(db: Session, version_id: int, candidates: list[dict]) -> int:  # 定义 insert_candidates：版本归属
    """幂等写入对齐候选：(version_id, para_id, surface) 唯一。"""
    inserted = 0 # 设定 inserted：保存当前步骤处理结果
    for c in candidates:  # 遍历处理：c in candidates:，逐项执行下方逻辑
        r = db.execute( # 调用 execute：执行数据库语句
            text(  # 处理text(
                "INSERT OR IGNORE INTO term_alignment_candidate" # 按业务契约完成当前步骤处理
                "(version_id,para_id,surface,match_type,target_term_id,confidence,decision,created_at) "  # 处理版本归属、置信度、创建时间
                "VALUES(:v,:p,:s,:mt,:tid,:conf,'pending',:ca)" # 调用 VALUES：执行对应业务步骤
            ),
            {"v": version_id, "p": c.get("para_id"), "s": c["surface"],  # 处理版本归属
             "mt": c["match_type"], "tid": c.get("target_term_id"), # 映射 mt → c["match_type"], "tid": c.get("target_term_id")，用于筛选与中文展示
             "conf": c.get("confidence", 0.5), "ca": _now()},  # 处理置信度
        )
        inserted += r.rowcount if r.rowcount > 0 else 0 # 传入 inserted + 参数
    return inserted # 返回当前计算或渲染结果


def list_candidates(db: Session, version_id: int, decision: str | None, match_type: str | None,  # 定义 list_candidates：版本归属
                    limit: int, offset: int) -> tuple[list[dict], int]:  # 处理偏移量、分页上限
    where = "c.version_id=:v"  # 设定 where：版本归属
    params: dict[str, Any] = {"v": version_id}  # 设定 请求参数：版本归属
    if decision:  # 条件判定：decision:，命中后进入对应处理分支
        where += " AND c.decision=:d" # 传入 where + 参数
        params["d"] = decision  # 设定 请求参数：请求参数
    if match_type:  # 条件判定：match_type:，命中后进入对应处理分支
        where += " AND c.match_type=:mt" # 传入 where + 参数
        params["mt"] = match_type  # 设定 请求参数：请求参数
    total = db.execute(  # 设定 总条数：总条数
        text(f"SELECT COUNT(*) FROM term_alignment_candidate c WHERE {where}"), params  # 处理请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            f"SELECT c.*, t.canonical AS target_canonical, t.definition AS target_definition, "  # 处理权威定义
            f"t.label_en AS target_label_en, p.page_no AS page_no "  # 处理英文标签
            f"FROM term_alignment_candidate c " # 按业务契约完成当前步骤处理
            f"LEFT JOIN term t ON t.id=c.target_term_id "  # 设定 运行术语库：运行术语库
            f"LEFT JOIN paragraph p ON p.id=c.para_id " # 传入或设定 对应字段：按业务契约赋值
            f"WHERE {where} ORDER BY c.id LIMIT :lim OFFSET :off" # 按业务契约完成当前步骤处理
        ),
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出


def get_candidate(db: Session, candidate_id: int) -> dict | None: # 调用 get_candidate：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM term_alignment_candidate WHERE id=:id"), {"id": candidate_id} # 调用 text：执行对应业务步骤
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def decide_candidate(db: Session, candidate_id: int, decision: str, user_id: int) -> dict | None:  # 定义 decide_candidate：操作人标识
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE term_alignment_candidate SET decision=:d, decided_by=:u, decided_at=:t " # 调用 text：执行对应业务步骤
             "WHERE id=:id"), # 传入 "WHERE id 参数
        {"d": decision, "u": user_id, "t": _now(), "id": candidate_id},  # 处理操作人标识
    )
    return get_candidate(db, candidate_id) # 调用 get_candidate：执行对应业务步骤


def get_latest_confirmed_version(db: Session, document_id: int) -> dict | None:  # 定义 get_latest_confirmed_version：文档归属
    row = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT v.* FROM document_version v "  # 处理文档版本表
            "JOIN doctrine_profile p ON p.version_id=v.id AND p.profile_status='confirmed' "  # 设定 版本归属：版本归属
            "WHERE v.document_id=:d ORDER BY v.version_no DESC LIMIT 1"  # 设定 文档归属：文档归属
        ),
        {"d": document_id},  # 处理文档归属
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤

"""术语对齐仓储：term / term_alt_label / term_alignment_candidate 数据访问。"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_term_dict(db: Session, max_clearance: int) -> tuple[list[dict], dict[str, list[dict]], dict[str, int]]:
    """加载术语库：返回 (术语列表, 别名字面量→命中项, 归一key→term_id)。

    别名/缩写命中用于 synonym_acronym；canonical 中文主名与 label_en 英文别名
    命中均视为 existing（英文条令原文靠 label_en 才能命中）。全部 key 走
    term_match.normalize_key 归一，与抽取/对齐匹配规则保持一致。
    密级过滤在服务端强制（防止侧信道）。
    """
    from app.domain.services.term_match import normalize_key

    rows = db.execute(
        text("SELECT id, canonical, label_en, language, definition, domain, classification FROM term "
             "WHERE deleted_at IS NULL AND classification <= :mc ORDER BY id"),
        {"mc": max_clearance},
    ).mappings().all()
    terms = [dict(r) for r in rows]
    canonical_map: dict[str, int] = {}
    for t in terms:
        ck = normalize_key(t["canonical"])
        if ck:
            canonical_map[ck] = t["id"]
        # 英文别名入典：归一后与中文主名同指一个 term_id
        if t.get("label_en"):
            ek = normalize_key(t["label_en"])
            if ek:
                canonical_map.setdefault(ek, t["id"])
    alias_rows = db.execute(
        text("SELECT a.term_id, a.label, a.label_type, t.canonical, t.classification "
             "FROM term_alt_label a JOIN term t ON t.id=a.term_id "
             "WHERE t.deleted_at IS NULL AND t.classification <= :mc"),
        {"mc": max_clearance},
    ).mappings().all()
    alias_map: dict[str, list[dict]] = {}
    for a in alias_rows:
        key = normalize_key(a["label"])
        alias_map.setdefault(key, []).append({
            "term_id": a["term_id"], "label": a["label"],
            "label_type": a["label_type"], "canonical": a["canonical"],
        })
    return terms, alias_map, canonical_map


def count_candidates(db: Session, version_id: int) -> int:
    return db.execute(
        text("SELECT COUNT(*) FROM term_alignment_candidate WHERE version_id=:v"), {"v": version_id}
    ).scalar_one()


def insert_candidates(db: Session, version_id: int, candidates: list[dict]) -> int:
    """幂等写入对齐候选：(version_id, para_id, surface) 唯一。"""
    inserted = 0
    for c in candidates:
        r = db.execute(
            text(
                "INSERT OR IGNORE INTO term_alignment_candidate"
                "(version_id,para_id,surface,match_type,target_term_id,confidence,decision,created_at) "
                "VALUES(:v,:p,:s,:mt,:tid,:conf,'pending',:ca)"
            ),
            {"v": version_id, "p": c.get("para_id"), "s": c["surface"],
             "mt": c["match_type"], "tid": c.get("target_term_id"),
             "conf": c.get("confidence", 0.5), "ca": _now()},
        )
        inserted += r.rowcount if r.rowcount > 0 else 0
    return inserted


def list_candidates(db: Session, version_id: int, decision: str | None, match_type: str | None,
                    limit: int, offset: int) -> tuple[list[dict], int]:
    where = "c.version_id=:v"
    params: dict[str, Any] = {"v": version_id}
    if decision:
        where += " AND c.decision=:d"
        params["d"] = decision
    if match_type:
        where += " AND c.match_type=:mt"
        params["mt"] = match_type
    total = db.execute(
        text(f"SELECT COUNT(*) FROM term_alignment_candidate c WHERE {where}"), params
    ).scalar_one()
    rows = db.execute(
        text(
            f"SELECT c.*, t.canonical AS target_canonical, t.definition AS target_definition, "
            f"t.label_en AS target_label_en, p.page_no AS page_no "
            f"FROM term_alignment_candidate c "
            f"LEFT JOIN term t ON t.id=c.target_term_id "
            f"LEFT JOIN paragraph p ON p.id=c.para_id "
            f"WHERE {where} ORDER BY c.id LIMIT :lim OFFSET :off"
        ),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [dict(r) for r in rows], total


def get_candidate(db: Session, candidate_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM term_alignment_candidate WHERE id=:id"), {"id": candidate_id}
    ).mappings().first()
    return dict(row) if row else None


def decide_candidate(db: Session, candidate_id: int, decision: str, user_id: int) -> dict | None:
    db.execute(
        text("UPDATE term_alignment_candidate SET decision=:d, decided_by=:u, decided_at=:t "
             "WHERE id=:id"),
        {"d": decision, "u": user_id, "t": _now(), "id": candidate_id},
    )
    return get_candidate(db, candidate_id)


def get_latest_confirmed_version(db: Session, document_id: int) -> dict | None:
    row = db.execute(
        text(
            "SELECT v.* FROM document_version v "
            "JOIN doctrine_profile p ON p.version_id=v.id AND p.profile_status='confirmed' "
            "WHERE v.document_id=:d ORDER BY v.version_no DESC LIMIT 1"
        ),
        {"d": document_id},
    ).mappings().first()
    return dict(row) if row else None

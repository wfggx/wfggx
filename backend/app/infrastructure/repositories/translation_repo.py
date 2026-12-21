"""译文管理仓储：译文列表 / 写入 / 更新 / 查询。"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.repositories.repo_common import _now


def _translation_dto(t: dict) -> dict:
    return {
        "id": t["id"], "documentId": t["document_id"], "versionId": t.get("version_id"),
        "paraId": t.get("para_id"), "sourceLang": t["source_lang"],
        "targetLang": t["target_lang"], "sourceText": t["source_text"],
        "translatedText": t["translated_text"], "method": t["method"],
        "channel": t.get("channel") or "rule",
        "degradedFrom": json.loads(t.get("degraded_from") or "[]"),
        "model": t.get("model"),
        "confidence": t.get("confidence"), "status": t["status"],
        "createdAt": t["created_at"],
    }


def list_translations(db: Session, document_id: int, target_lang: str | None,
                      limit: int, offset: int, max_clearance: int) -> tuple[list[dict], int]:
    where = "t.document_id=:d AND d.classification <= :mc"
    params: dict[str, Any] = {"d": document_id, "mc": max_clearance}
    if target_lang:
        where += " AND t.target_lang=:tl"
        params["tl"] = target_lang
    total = db.execute(
        text(f"SELECT COUNT(*) FROM translation t JOIN document d ON d.id=t.document_id WHERE {where}"),
        params,
    ).scalar_one()
    rows = db.execute(
        text(f"SELECT t.* FROM translation t JOIN document d ON d.id=t.document_id "
             f"WHERE {where} ORDER BY t.id LIMIT :lim OFFSET :off"),
        {**params, "lim": limit, "off": offset},
    ).mappings().all()
    return [_translation_dto(dict(r)) for r in rows], total


def upsert_translation(db: Session, *, document_id: int, version_id: int | None,
                       para_id: int, source_lang: str, target_lang: str,
                       source_text: str, translated_text: str, method: str,
                       confidence: float | None, user_id: int,
                       channel: str = "rule", degraded_from: list | None = None,
                       model: str | None = None) -> int:
    now = _now()
    db.execute(
        text(
            "INSERT INTO translation(document_id,version_id,para_id,source_lang,target_lang,"
            "source_text,translated_text,method,confidence,status,created_by,created_at,updated_at,"
            "channel,degraded_from,model) "
            "VALUES(:d,:v,:p,:sl,:tl,:st,:tt,:m,:cf,'draft',:u,:ca,:ua,:ch,:df,:md) "
            "ON CONFLICT(version_id,para_id,target_lang) DO UPDATE SET "
            "translated_text=excluded.translated_text, source_text=excluded.source_text,"
            "method=excluded.method, confidence=excluded.confidence, updated_at=excluded.updated_at,"
            "channel=excluded.channel, degraded_from=excluded.degraded_from, model=excluded.model"
        ),
        {"d": document_id, "v": version_id, "p": para_id, "sl": source_lang,
         "tl": target_lang, "st": source_text, "tt": translated_text, "m": method,
         "cf": confidence, "u": user_id, "ca": now, "ua": now,
         "ch": channel, "df": json.dumps(degraded_from or [], ensure_ascii=False), "md": model},
    )
    row = db.execute(
        text("SELECT id FROM translation WHERE version_id=:v AND para_id=:p AND target_lang=:tl"),
        {"v": version_id, "p": para_id, "tl": target_lang},
    ).first()
    return int(row[0])


def update_translation(db: Session, document_id: int, translation_id: int,
                       translated_text: str, status: str | None) -> dict | None:
    sets = "translated_text=:t, updated_at=:ua"
    params: dict[str, Any] = {"t": translated_text, "ua": _now(), "id": translation_id, "d": document_id}
    if status:
        sets += ", status=:s"
        params["s"] = status
    db.execute(text(f"UPDATE translation SET {sets} WHERE id=:id AND document_id=:d"), params)
    row = db.execute(text("SELECT * FROM translation WHERE id=:id"), {"id": translation_id}).mappings().first()
    return _translation_dto(dict(row)) if row else None


def get_translation(db: Session, translation_id: int, max_clearance: int) -> dict | None:
    row = db.execute(
        text("SELECT t.* FROM translation t JOIN document d ON d.id=t.document_id "
             "WHERE t.id=:id AND d.classification <= :mc"),
        {"id": translation_id, "mc": max_clearance},
    ).mappings().first()
    return _translation_dto(dict(row)) if row else None


def compare_segments(db: Session, document_id: int, target_lang: str | None,
                     limit: int, offset: int, max_clearance: int) -> tuple[list[dict], int]:
    """逐段对照：以段落为骨架 LEFT JOIN 译文，按页码/段序对齐。

    每条返回 sourceText（原文）与 translatedText（译文或空），并带译文 id/status/channel，
    便于前端左右对照、逐段校对批准。未生成译文的段落也会返回（translatedText=None）。
    """
    doc = db.execute(
        text("SELECT id FROM document WHERE id=:d AND deleted_at IS NULL AND classification <= :mc"),
        {"d": document_id, "mc": max_clearance},
    ).first()
    if not doc:
        return [], 0
    v = db.execute(
        text("SELECT id FROM document_version WHERE document_id=:d "
             "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}
    ).first()
    if not v:
        return [], 0
    version_id = int(v[0])
    lang = target_lang or "zh"
    total = db.execute(
        text("SELECT COUNT(*) FROM paragraph WHERE version_id=:v"), {"v": version_id}
    ).scalar_one()
    rows = db.execute(
        text(
            "SELECT p.id AS para_id, p.page_no, p.para_index, p.text AS source_text, "
            "       t.id AS trans_id, t.translated_text, t.status, t.channel, t.method, "
            "       t.confidence, t.degraded_from, t.target_lang, t.source_lang "
            "FROM paragraph p "
            "LEFT JOIN translation t ON t.para_id=p.id AND t.version_id=p.version_id "
            "   AND t.target_lang=:tl "
            "WHERE p.version_id=:v ORDER BY p.page_no, p.para_index LIMIT :lim OFFSET :off"
        ),
        {"v": version_id, "tl": lang, "lim": limit, "off": offset},
    ).mappings().all()
    items = []
    for r in rows:
        d = dict(r)
        items.append({
            "paraId": d["para_id"], "pageNo": d["page_no"], "paraIndex": d["para_index"],
            "sourceText": d["source_text"],
            "translationId": d["trans_id"],
            "translatedText": d["translated_text"],
            "status": d["status"] or "missing",
            "channel": d["channel"] or "rule",
            "method": d["method"],
            "confidence": d["confidence"],
            "degradedFrom": json.loads(d["degraded_from"] or "[]"),
            "targetLang": lang, "sourceLang": d["source_lang"],
        })
    return items, total

"""对话助手会话与消息仓储（M19）。

职责单一：会话/消息的 CRUD，不含任何 LLM 或业务检索逻辑。
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.repositories.repo_common import _now


def create_session(db: Session, *, user_id: int, title: str,
                   context: dict | None = None) -> dict:
    now = _now()
    cur = db.execute(
        text("INSERT INTO chat_session(user_id,title,context_json,created_at,updated_at) "
             "VALUES(:u,:t,:c,:ca,:ua)"),
        {"u": user_id, "t": title, "c": json.dumps(context or {}, ensure_ascii=False),
         "ca": now, "ua": now},
    )
    db.commit()
    return get_session(db, int(cur.lastrowid), user_id)  # type: ignore[arg-type]


def get_session(db: Session, session_id: int, user_id: int) -> dict | None:
    row = db.execute(
        text("SELECT * FROM chat_session WHERE id=:id AND user_id=:u"),
        {"id": session_id, "u": user_id},
    ).mappings().first()
    if not row:
        return None
    d = dict(row)
    d["context"] = _loads(d.pop("context_json"))
    return d


def list_sessions(db: Session, user_id: int, limit: int = 50) -> list[dict]:
    rows = db.execute(
        text("SELECT * FROM chat_session WHERE user_id=:u ORDER BY updated_at DESC LIMIT :l"),
        {"u": user_id, "l": limit},
    ).mappings().all()
    out = []
    for r in rows:
        d = dict(r)
        d["context"] = _loads(d.pop("context_json"))
        d["messageCount"] = db.execute(
            text("SELECT COUNT(*) FROM chat_message WHERE session_id=:s"), {"s": d["id"]}
        ).scalar_one()
        out.append(d)
    return out


def update_session(db: Session, session_id: int, user_id: int, *,
                   title: str | None = None, context: dict | None = None) -> dict | None:
    cur = get_session(db, session_id, user_id)
    if not cur:
        return None
    sets, params = [], {"id": session_id, "u": user_id}
    if title is not None:
        sets.append("title=:t"); params["t"] = title
    if context is not None:
        sets.append("context_json=:c")
        params["c"] = json.dumps(context, ensure_ascii=False)
    sets.append("updated_at=:ua"); params["ua"] = _now()
    db.execute(text(f"UPDATE chat_session SET {','.join(sets)} WHERE id=:id AND user_id=:u"), params)
    db.commit()
    return get_session(db, session_id, user_id)


def delete_session(db: Session, session_id: int, user_id: int) -> bool:
    db.execute(text("DELETE FROM chat_message WHERE session_id IN "
                    "(SELECT id FROM chat_session WHERE id=:id AND user_id=:u)"),
               {"id": session_id, "u": user_id})
    cur = db.execute(text("DELETE FROM chat_session WHERE id=:id AND user_id=:u"),
                     {"id": session_id, "u": user_id})
    db.commit()
    return cur.rowcount > 0


def add_message(db: Session, *, session_id: int, role: str, content: str,
                intent: str | None = None, tool_calls: list | None = None,
                citations: list | None = None, evidence: dict | None = None) -> dict:
    now = _now()
    cur = db.execute(
        text("INSERT INTO chat_message(session_id,role,content,intent,tool_calls_json,"
             "citations_json,evidence_json,created_at) VALUES(:s,:r,:co,:i,:t,:c,:e,:ca)"),
        {"s": session_id, "r": role, "co": content, "i": intent,
         "t": json.dumps(tool_calls or [], ensure_ascii=False),
         "c": json.dumps(citations or [], ensure_ascii=False),
         "e": json.dumps(evidence or {}, ensure_ascii=False), "ca": now},
    )
    db.execute(text("UPDATE chat_session SET updated_at=:ua WHERE id=:s"),
               {"ua": now, "s": session_id})
    db.commit()
    row = db.execute(text("SELECT * FROM chat_message WHERE id=:id"),
                     {"id": int(cur.lastrowid)}).mappings().first()  # type: ignore[arg-type]
    return _message_dto(dict(row))  # type: ignore[arg-type]


def list_messages(db: Session, session_id: int, user_id: int,
                  limit: int = 100) -> list[dict]:
    owned = get_session(db, session_id, user_id)
    if not owned:
        return []
    rows = db.execute(
        text("SELECT * FROM chat_message WHERE session_id=:s ORDER BY id ASC LIMIT :l"),
        {"s": session_id, "l": limit},
    ).mappings().all()
    return [_message_dto(dict(r)) for r in rows]


def recent_messages(db: Session, session_id: int, turns: int = 6) -> list[dict]:
    """取最近 N 轮消息用于多轮上下文（按时间正序）。"""
    rows = db.execute(
        text("SELECT role,content FROM chat_message WHERE session_id=:s "
             "ORDER BY id DESC LIMIT :l"), {"s": session_id, "l": turns}
    ).mappings().all()
    return [dict(r) for r in reversed(rows)]


def _message_dto(d: dict) -> dict:
    d["toolCalls"] = _loads(d.pop("tool_calls_json"))
    d["citations"] = _loads(d.pop("citations_json"))
    d["evidence"] = _loads(d.pop("evidence_json"))
    return d


def _loads(raw: Any) -> Any:
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return {}

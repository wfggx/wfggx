"""对话助手会话与消息仓储（M19）。

职责单一：会话/消息的 CRUD，不含任何 LLM 或业务检索逻辑。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.infrastructure.repositories.repo_common import _now  # 引入 app.infrastructure.repositories.repo_common：提供本模块所需的基础能力


def create_session(db: Session, *, user_id: int, title: str,  # 定义 create_session：操作人标识、标题
                   context: dict | None = None) -> dict: # 接口入参 context，由调用方按契约传入
    now = _now() # 调用 _now：执行对应业务步骤
    cur = db.execute( # 调用 execute：执行数据库语句
        text("INSERT INTO chat_session(user_id,title,context_json,created_at,updated_at) "  # 处理创建时间、更新时间、操作人标识、标题
             "VALUES(:u,:t,:c,:ca,:ua)"), # 调用 VALUES：执行对应业务步骤
        {"u": user_id, "t": title, "c": json.dumps(context or {}, ensure_ascii=False),  # 设定 操作人标识、标题：操作人标识、标题
         "ca": now, "ua": now}, # 映射 ca → now, "ua": now}，用于筛选与中文展示
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return get_session(db, int(cur.lastrowid), user_id)  # type: ignore[arg-type]


def get_session(db: Session, session_id: int, user_id: int) -> dict | None:  # 定义 get_session：操作人标识
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM chat_session WHERE id=:id AND user_id=:u"), # 传入或设定 对应字段：操作人标识
        {"id": session_id, "u": user_id},  # 处理操作人标识
    ).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    d = dict(row) # 调用 dict：执行对应业务步骤
    d["context"] = _loads(d.pop("context_json")) # 调用 pop：执行对应业务步骤
    return d # 返回当前计算或渲染结果


def list_sessions(db: Session, user_id: int, limit: int = 50) -> list[dict]:  # 定义 list_sessions：操作人标识、分页上限
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM chat_session WHERE user_id=:u ORDER BY updated_at DESC LIMIT :l"),  # 设定 操作人标识：更新时间
        {"u": user_id, "l": limit},  # 处理操作人标识、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    out = [] # 设定 out：保存当前步骤处理结果
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        d["context"] = _loads(d.pop("context_json")) # 调用 pop：执行对应业务步骤
        d["messageCount"] = db.execute( # 调用 execute：执行数据库语句
            text("SELECT COUNT(*) FROM chat_message WHERE session_id=:s"), {"s": d["id"]} # 调用 COUNT：执行对应业务步骤
        ).scalar_one() # 调用 scalar_one：执行对应业务步骤
        out.append(d) # 调用 append：追加条目到集合
    return out # 返回当前计算或渲染结果


def update_session(db: Session, session_id: int, user_id: int, *,  # 定义 update_session：操作人标识
                   title: str | None = None, context: dict | None = None) -> dict | None:  # 设定 标题：标题
    cur = get_session(db, session_id, user_id)  # 设定 cur：操作人标识
    if not cur:  # 条件判定：not cur:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    sets, params = [], {"id": session_id, "u": user_id}  # 设定 请求参数：操作人标识
    if title is not None:  # 条件判定：标题，命中后进入对应处理分支
        sets.append("title=:t"); params["t"] = title  # 设定 标题：请求参数、标题
    if context is not None:  # 条件判定：context is not None:，命中后进入对应处理分支
        sets.append("context_json=:c") # 调用 append：追加条目到集合
        params["c"] = json.dumps(context, ensure_ascii=False)  # 设定 请求参数：请求参数
    sets.append("updated_at=:ua"); params["ua"] = _now()  # 设定 更新时间：请求参数
    db.execute(text(f"UPDATE chat_session SET {','.join(sets)} WHERE id=:id AND user_id=:u"), params)  # 写入数据库：操作人标识、请求参数
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return get_session(db, session_id, user_id)  # 返回操作人标识，作为本步骤输出


def delete_session(db: Session, session_id: int, user_id: int) -> bool:  # 定义 delete_session：操作人标识
    db.execute(text("DELETE FROM chat_message WHERE session_id IN "  # 写入数据库：按业务条件操作真实数据
                    "(SELECT id FROM chat_session WHERE id=:id AND user_id=:u)"), # 传入或设定 对应字段：操作人标识
               {"id": session_id, "u": user_id})  # 处理操作人标识
    cur = db.execute(text("DELETE FROM chat_session WHERE id=:id AND user_id=:u"),  # 设定 cur：操作人标识
                     {"id": session_id, "u": user_id})  # 处理操作人标识
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return cur.rowcount > 0 # 返回当前计算或渲染结果


def add_message(db: Session, *, session_id: int, role: str, content: str,  # 定义 add_message：角色
                intent: str | None = None, tool_calls: list | None = None, # 接口入参 intent，由调用方按契约传入
                citations: list | None = None, evidence: dict | None = None) -> dict: # 接口入参 citations，由调用方按契约传入
    now = _now() # 调用 _now：执行对应业务步骤
    cur = db.execute( # 调用 execute：执行数据库语句
        text("INSERT INTO chat_message(session_id,role,content,intent,tool_calls_json,"  # 处理角色
             "citations_json,evidence_json,created_at) VALUES(:s,:r,:co,:i,:t,:c,:e,:ca)"),  # 处理创建时间
        {"s": session_id, "r": role, "co": content, "i": intent,  # 处理角色
         "t": json.dumps(tool_calls or [], ensure_ascii=False), # 映射 t → json.dumps(tool_calls or [], ensure_ascii=False)，用于筛选与中文展示
         "c": json.dumps(citations or [], ensure_ascii=False), # 映射 c → json.dumps(citations or [], ensure_ascii=False)，用于筛选与中文展示
         "e": json.dumps(evidence or {}, ensure_ascii=False), "ca": now},  # 设定 证据锚点：证据锚点
    )
    db.execute(text("UPDATE chat_session SET updated_at=:ua WHERE id=:s"),  # 写入数据库：更新时间
               {"ua": now, "s": session_id}) # 按业务契约完成当前步骤处理
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    row = db.execute(text("SELECT * FROM chat_message WHERE id=:id"), # 调用 text：执行对应业务步骤
                     {"id": int(cur.lastrowid)}).mappings().first()  # type: ignore[arg-type]
    return _message_dto(dict(row))  # type: ignore[arg-type]


def list_messages(db: Session, session_id: int, user_id: int,  # 定义 list_messages：操作人标识
                  limit: int = 100) -> list[dict]:  # 设定 分页上限：分页上限
    owned = get_session(db, session_id, user_id)  # 设定 owned：操作人标识
    if not owned:  # 条件判定：not owned:，命中后进入对应处理分支
        return [] # 返回当前计算或渲染结果
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM chat_message WHERE session_id=:s ORDER BY id ASC LIMIT :l"), # 调用 text：执行对应业务步骤
        {"s": session_id, "l": limit},  # 处理分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [_message_dto(dict(r)) for r in rows] # 调用 dict：执行对应业务步骤


def recent_messages(db: Session, session_id: int, turns: int = 6) -> list[dict]: # 调用 recent_messages：执行对应业务步骤
    """取最近 N 轮消息用于多轮上下文（按时间正序）。"""
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT role,content FROM chat_message WHERE session_id=:s "  # 设定 角色：角色
             "ORDER BY id DESC LIMIT :l"), {"s": session_id, "l": turns} # 按业务契约完成当前步骤处理
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in reversed(rows)] # 调用 reversed：执行对应业务步骤


def _message_dto(d: dict) -> dict: # 调用 _message_dto：执行对应业务步骤
    d["toolCalls"] = _loads(d.pop("tool_calls_json")) # 调用 pop：执行对应业务步骤
    d["citations"] = _loads(d.pop("citations_json")) # 调用 pop：执行对应业务步骤
    d["evidence"] = _loads(d.pop("evidence_json"))  # 设定 证据锚点：证据锚点
    return d # 返回当前计算或渲染结果


def _loads(raw: Any) -> Any: # 调用 _loads：执行对应业务步骤
    if not raw:  # 条件判定：not raw:，命中后进入对应处理分支
        return {} # 返回当前计算或渲染结果
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        return json.loads(raw) # 调用 loads：解析 JSON 文本为对象
    except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return {} # 返回当前计算或渲染结果

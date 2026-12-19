"""对话助手编排服务（M19）。

流水线：意图识别（规则）→ 确定性检索（tools）→ 模型语言组织（Ollama）
→ 失败降级为确定性文本。多轮上下文来自会话历史。

关键约束：模型只"组织语言"，不"生成知识"——事实全部来自工具检索结果。
"""
from __future__ import annotations

import json

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.domain.services import chat_tools
from app.infrastructure.repositories import chat_repo

logger = get_logger(__name__)
_settings = get_settings()

SYSTEM_PROMPT = (
    "你是军事条令知识库的助手。严格依据提供的【检索事实】回答，不得编造事实或数字。"
    "回答简洁（≤150字），先给结论再列要点，全程用中文。"
    "【检索事实】中若含英文字段（如 labelEn、英文定义），不要照搬英文，只提取其中的中文信息或用中文概述。"
    "若事实不足以回答，直接说明。"
)


def _organize_with_model(question: str, tool: dict, history: list[dict]) -> tuple[str, str]:
    """调用 Ollama 组织语言。返回 (文本, 通道)。失败抛异常由调用方降级。"""
    facts = tool.get("text") or ""
    items = tool.get("items", [])
    if items:
        # 只把中文可读字段喂给模型，避免 1.5b 照搬英文定义
        cn_keys = {"term", "label", "name", "code", "viewpoint", "title", "quote",
                   "relation", "table", "labelEn", "status", "domain", "layer",
                   "count", "total", "evidenceCount", "text"}
        clean = [{k: v for k, v in it.items() if k in cn_keys and v}
                 for it in items[:6] if isinstance(it, dict)]
        facts += "\n" + json.dumps(clean, ensure_ascii=False)
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in history[-6:]:
        msgs.append({"role": h["role"], "content": h["content"][:200]})
    msgs.append({"role": "user",
                 "content": f"【检索事实】\n{facts}\n\n【用户问题】{question}\n\n请依据事实回答："})
    base = _settings.ollama_base_url.rstrip("/")
    # base_url 可能已含 /v1（现有 provider 约定），避免重复拼接
    url = base + "/chat/completions" if base.endswith("/v1") else base + "/v1/chat/completions"
    resp = httpx.post(url, json={
        "model": _settings.ollama_model, "messages": msgs,
        "temperature": 0.2, "max_tokens": 220, "stream": False,
    }, timeout=60)
    if resp.status_code != 200:
        raise RuntimeError(f"ollama_{resp.status_code}")
    text = (resp.json()["choices"][0]["message"]["content"] or "").strip()
    if not text:
        raise RuntimeError("empty_text")
    return text, "ollama"


def _deterministic_answer(question: str, tool: dict, intent: str) -> str:
    """模型不可用时的确定性兜底：直接格式化检索事实。"""
    label = chat_tools.INTENT_LABELS.get(intent, "知识查询")
    text = tool.get("text") or "未检索到相关信息。"
    items = tool.get("items", [])
    lines = [f"【{label}】{text}"]
    if items:
        lines.append("")
        for it in items[:5]:
            if isinstance(it, dict):
                head = it.get("term") or it.get("label") or it.get("name") or it.get("code") \
                    or it.get("relation") or it.get("table") or it.get("title") or "条目"
                detail = it.get("definition") or it.get("text") or it.get("quote") or ""
                lines.append(f"· {head}" + (f" — {str(detail)[:100]}" if detail else ""))
    cites = tool.get("citations", [])
    if cites:
        lines.append("")
        lines.append("可跳转：" + "、".join(f"{c['label']}" for c in cites[:4]))
    return "\n".join(lines)


def answer(db: Session, *, user_id: int, message: str,
           session_id: int | None = None, context: dict | None = None) -> dict:
    """主入口：处理一轮对话，返回 assistant 消息 DTO。"""
    context = context or {}
    if not (message or "").strip():
        from app.core.errors import BadRequestError
        raise BadRequestError("消息不能为空")

    # 1) 会话：无则按首问建会话，标题取问题前 24 字
    if session_id:
        session = chat_repo.get_session(db, session_id, user_id)
        if not session:
            from app.core.errors import NotFoundError
            raise NotFoundError("会话不存在")
        if context:
            session = chat_repo.update_session(db, session_id, user_id,
                                               context={**session.get("context", {}), **context})
    else:
        session = chat_repo.create_session(
            db, user_id=user_id, title=message.strip()[:24], context=context)
        session_id = session["id"]

    # 2) 用户消息落库
    chat_repo.add_message(db, session_id=session_id, role="user", content=message.strip())

    # 3) 意图识别 + 确定性检索
    history = chat_repo.recent_messages(db, session_id, turns=6)
    intent = chat_tools.detect_intent(message, context)
    tool = chat_tools.run_tool(intent, db, message, session.get("maxClearance", 3), context)

    # 4) 模型语言组织（失败自动降级）
    channel = "rule"
    try:
        text, channel = _organize_with_model(message, tool, history[:-1])
    except Exception as exc:  # noqa: BLE001 - 任何模型异常都降级
        logger.warning("对话助手模型组织失败，降级确定性文本: %s", exc)
        text = _deterministic_answer(message, tool, intent)

    # 5) assistant 消息落库
    dto = chat_repo.add_message(
        db, session_id=session_id, role="assistant", content=text, intent=intent,
        tool_calls=[{"type": tool.get("type"), "title": tool.get("title"),
                     "total": tool.get("total", 0)}],
        citations=tool.get("citations", []),
    )
    dto["sessionId"] = session_id
    dto["channel"] = channel
    dto["intentLabel"] = chat_tools.INTENT_LABELS.get(intent, intent)
    return dto

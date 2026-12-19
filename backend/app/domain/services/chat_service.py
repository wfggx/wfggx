"""对话助手编排服务（M19 + M20 事实保真）。

流水线：意图识别（规则）→ 确定性检索（tools）→ 模型语言组织（Ollama）
→ 逐句事实锚定（grounding）→ 低保真度自动降级为确定性原文回显。多轮上下文来自会话历史。

关键约束：模型只"组织语言"，不"生成知识"——事实全部来自工具检索结果。
M20 增加：模型的每一句都必须能逐字回显到检索事实原文，否则判定为编造并降级。
"""
from __future__ import annotations

import json

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.domain.services import chat_grounding, chat_tools
from app.infrastructure.repositories import chat_repo

logger = get_logger(__name__)
_settings = get_settings()

SYSTEM_PROMPT = (
    "你是军事条令知识库的助手。严格依据【检索事实】逐句回答，不得编造事实或数字。"
    "每条事实前有 [F编号]，你回答时每一句结论末尾必须标注其依据的 [F编号]，"
    "例如：联合作战由多国部队协同实施 [F1]。"
    "禁止照搬英文字段名或英文表名，只用中文表述；事实中若含英文定义，只提取中文信息或用中文概述。"
    "回答简洁（≤150字），先给结论再列要点。若事实不足以回答，直接说明。"
)


def _numbered_facts(tool: dict) -> tuple[str, list[dict]]:
    """把检索事实编号化，供模型逐句引用；返回 (文本, 事实列表)。"""
    facts = chat_grounding.build_facts(tool)
    lines = []
    for f in facts:
        meta = f["meta"]
        src = "".join(
            f"（出处：{meta[k]}）" for k in ("doc", "page") if meta.get(k)
        )
        text = f["text"].replace("\n", " ")
        lines.append(f"[{f['id']}] {text[:200]}{src}")
    return "\n".join(lines), facts


def _organize_with_model(question: str, tool: dict, history: list[dict]) -> tuple[str, str]:
    """调用 Ollama 组织语言。返回 (文本, 通道)。失败抛异常由调用方降级。"""
    facts_text, _ = _numbered_facts(tool)
    if not facts_text:
        facts_text = tool.get("text") or ""
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in history[-6:]:
        msgs.append({"role": h["role"], "content": h["content"][:200]})
    msgs.append({"role": "user",
                 "content": f"【检索事实】\n{facts_text}\n\n【用户问题】{question}\n\n请依据事实逐句回答："})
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
    """模型不可用/保真度不足时的确定性兜底：逐条事实原文回显。"""
    label = chat_tools.INTENT_LABELS.get(intent, "知识查询")
    facts = chat_grounding.build_facts(tool)
    lines = [f"【{label}】依据检索事实，逐条列出："]
    if not facts:
        lines.append(tool.get("text") or "未检索到相关信息。")
    for f in facts[:5]:
        meta = f["meta"]
        head = meta.get("label") or "事实"
        tail = "".join(
            f" · {meta[k]}" for k in ("doc", "page") if meta.get(k)
        )
        lines.append(f"· [{f['id']}] {head}：{f['text'][:120]}{tail}")
    cites = tool.get("citations", [])
    if cites:
        lines.append("可跳转：" + "、".join(f"{c['label']}" for c in cites[:4]))
    return "\n".join(lines)


def _evidence_payload(grounding: dict) -> dict:
    """把锚定结果裁剪为持久化所需的最小结构。"""
    return {
        "fidelity": grounding.get("fidelity", 0.0),
        "groundedRatio": grounding.get("groundedRatio", 0.0),
        "factCount": grounding.get("factCount", 0),
        "sentences": grounding.get("sentences", []),
    }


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
        channel = "rule"

    # 5) M20 事实保真：逐句锚定到原文；低保真度自动降级为原文回显
    grounding = chat_grounding.ground_answer(text, tool, intent)
    has_content = bool(tool.get("text") or tool.get("items"))
    no_facts = grounding.get("factCount", 0) == 0
    if channel == "ollama" and (chat_grounding.should_degrade(grounding) or (has_content and no_facts)):
        logger.warning(
            "模型回答保真度=%.2f（事实数=%d）不可信，降级为确定性原文回显",
            grounding["fidelity"], grounding.get("factCount", 0),
        )
        text = _deterministic_answer(message, tool, intent)
        channel = "rule"
        grounding = chat_grounding.ground_answer(text, tool, intent)

    # 6) assistant 消息落库（含逐句证据）
    dto = chat_repo.add_message(
        db, session_id=session_id, role="assistant", content=text, intent=intent,
        tool_calls=[{"type": tool.get("type"), "title": tool.get("title"),
                     "total": tool.get("total", 0)}],
        citations=tool.get("citations", []),
        evidence=_evidence_payload(grounding),
    )
    dto["sessionId"] = session_id
    dto["channel"] = channel
    dto["intentLabel"] = chat_tools.INTENT_LABELS.get(intent, intent)
    dto["fidelity"] = grounding.get("fidelity", 1.0)
    return dto

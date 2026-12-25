"""对话助手编排服务（M19 + M20 事实保真）。

流水线：意图识别（规则）→ 确定性检索（tools）→ 模型语言组织（Ollama）
→ 逐句事实锚定（grounding）→ 低保真度自动降级为确定性原文回显。多轮上下文来自会话历史。

关键约束：模型只"组织语言"，不"生成知识"——事实全部来自工具检索结果。
M20 增加：模型的每一句都必须能逐字回显到检索事实原文，否则判定为编造并降级。
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力

import httpx  # 引入 httpx：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.config import get_settings  # 引入 app.core.config：提供本模块所需的基础能力
from app.core.logging import get_logger  # 引入 app.core.logging：提供本模块所需的基础能力
from app.domain.services import chat_grounding, chat_tools  # 引入 app.domain.services：提供本模块所需的基础能力
from app.infrastructure.repositories import chat_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力

logger = get_logger(__name__) # 初始化模块日志器，用于运行留痕与故障追踪
_settings = get_settings() # 加载系统配置（含数据库路径、通道策略与密级设置）

SYSTEM_PROMPT = ( # 定义模块级常量 SYSTEM_PROMPT，约束处理边界
    "你是军事条令知识库的助手。严格依据【检索事实】逐句回答，不得编造事实或数字。" # 按业务契约完成当前步骤处理
    "每条事实前有 [F编号]，你回答时每一句结论末尾必须标注其依据的 [F编号]，" # 按业务契约完成当前步骤处理
    "例如：联合作战由多国部队协同实施 [F1]。" # 按业务契约完成当前步骤处理
    "禁止照搬英文字段名或英文表名，只用中文表述；事实中若含英文定义，只提取中文信息或用中文概述。" # 按业务契约完成当前步骤处理
    "回答简洁（≤150字），先给结论再列要点。若事实不足以回答，直接说明。" # 按业务契约完成当前步骤处理
)


def _numbered_facts(tool: dict) -> tuple[str, list[dict]]: # 调用 _numbered_facts：执行对应业务步骤
    """把检索事实编号化，供模型逐句引用；返回 (文本, 事实列表)。"""
    facts = chat_grounding.build_facts(tool) # 调用 build_facts：执行对应业务步骤
    lines = [] # 设定 lines：保存当前步骤处理结果
    for f in facts:  # 遍历处理：f in facts:，逐项执行下方逻辑
        meta = f["meta"] # 设定 meta：保存当前步骤处理结果
        src = "".join( # 调用 join：执行对应业务步骤
            f"（出处：{meta[k]}）" for k in ("doc", "page") if meta.get(k)  # 执行调用：页码
        )
        text = f["text"].replace("\n", " ") # 调用 replace：执行对应业务步骤
        lines.append(f"[{f['id']}] {text[:200]}{src}") # 调用 append：追加条目到集合
    return "\n".join(lines), facts # 调用 join：执行对应业务步骤


def _organize_with_model(question: str, tool: dict, history: list[dict]) -> tuple[str, str]: # 调用 _organize_with_model：执行对应业务步骤
    """调用 Ollama 组织语言。返回 (文本, 通道)。失败抛异常由调用方降级。"""
    facts_text, _ = _numbered_facts(tool) # 调用 _numbered_facts：执行对应业务步骤
    if not facts_text:  # 条件判定：not facts_text:，命中后进入对应处理分支
        facts_text = tool.get("text") or "" # 调用 get：按键读取字段值
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]  # 设定 msgs：角色
    for h in history[-6:]:  # 遍历处理：h in history[-6:]:，逐项执行下方逻辑
        msgs.append({"role": h["role"], "content": h["content"][:200]})  # 执行调用：角色
    msgs.append({"role": "user",  # 处理角色
                 "content": f"【检索事实】\n{facts_text}\n\n【用户问题】{question}\n\n请依据事实逐句回答："}) # 映射 content → f"【检索事实】\n{facts_text}\n\n【用户问题】{question}\n\n请依据事实逐句回答："})，用于筛选与中文展示
    base = _settings.ollama_base_url.rstrip("/") # 调用 rstrip：执行对应业务步骤
    # base_url 可能已含 /v1（现有 provider 约定），避免重复拼接
    url = base + "/chat/completions" if base.endswith("/v1") else base + "/v1/chat/completions"
    resp = httpx.post(url, json={ # 调用 post：执行对应业务步骤
        "model": _settings.ollama_model, "messages": msgs,  # 处理模型
        "temperature": 0.2, "max_tokens": 220, "stream": False, # 映射 temperature → 0.2, "max_tokens": 220, "stream": False，用于筛选与中文展示
    }, timeout=60) # 传入 }, timeout 参数
    if resp.status_code != 200:  # 条件判定：resp.status_code != 200:，命中后进入对应处理分支
        raise RuntimeError(f"ollama_{resp.status_code}")  # 抛出异常：RuntimeError(f"ollama_{resp.status_code}")，中止当前流程并向上层传播
    text = (resp.json()["choices"][0]["message"]["content"] or "").strip() # 调用 strip：执行对应业务步骤
    if not text:  # 条件判定：not text:，命中后进入对应处理分支
        raise RuntimeError("empty_text")  # 抛出异常：RuntimeError("empty_text")，中止当前流程并向上层传播
    return text, "ollama" # 返回当前计算或渲染结果


def _deterministic_answer(question: str, tool: dict, intent: str) -> str: # 调用 _deterministic_answer：执行对应业务步骤
    """模型不可用/保真度不足时的确定性兜底：逐条事实原文回显。"""
    label = chat_tools.INTENT_LABELS.get(intent, "知识查询")  # 设定 中文字段标签映射：中文字段标签映射
    facts = chat_grounding.build_facts(tool) # 调用 build_facts：执行对应业务步骤
    lines = [f"【{label}】依据检索事实，逐条列出："]  # 设定 lines：中文字段标签映射
    if not facts:  # 条件判定：not facts:，命中后进入对应处理分支
        lines.append(tool.get("text") or "未检索到相关信息。") # 调用 get：按键读取字段值
    for f in facts[:8]:  # 展示前 8 条真实事实，覆盖画像/规模/样本等复合问题
        meta = f["meta"] # 设定 meta：保存当前步骤处理结果
        head = meta.get("label") or "事实"  # 设定 head：中文字段标签映射
        tail = "".join( # 调用 join：执行对应业务步骤
            f" · {meta[k]}" for k in ("doc", "page") if meta.get(k)  # 执行调用：页码
        )
        lines.append(f"· [{f['id']}] {head}：{f['text'][:120]}{tail}") # 调用 append：追加条目到集合
    cites = tool.get("citations", []) # 调用 get：按键读取字段值
    if cites:  # 条件判定：cites:，命中后进入对应处理分支
        lines.append("可跳转：" + "、".join(f"{c['label']}" for c in cites[:4]))  # 执行调用：中文字段标签映射
    return "\n".join(lines) # 调用 join：执行对应业务步骤


def _evidence_payload(grounding: dict) -> dict: # 调用 _evidence_payload：执行对应业务步骤
    """把锚定结果裁剪为持久化所需的最小结构。"""
    return { # 返回当前计算或渲染结果
        "fidelity": grounding.get("fidelity", 0.0), # 映射 fidelity → grounding.get("fidelity", 0.0)，用于筛选与中文展示
        "groundedRatio": grounding.get("groundedRatio", 0.0), # 映射 groundedRatio → grounding.get("groundedRatio", 0.0)，用于筛选与中文展示
        "factCount": grounding.get("factCount", 0), # 映射 factCount → grounding.get("factCount", 0)，用于筛选与中文展示
        "sentences": grounding.get("sentences", []), # 映射 sentences → grounding.get("sentences", [])，用于筛选与中文展示
    }


def answer(db: Session, *, user_id: int, message: str,  # 定义 answer：操作人标识
           session_id: int | None = None, context: dict | None = None) -> dict: # 接口入参 session_id，由调用方按契约传入
    """主入口：处理一轮对话，返回 assistant 消息 DTO。"""
    context = context or {} # 设定 context：保存当前步骤处理结果
    if not (message or "").strip():  # 条件判定：not (message or "").strip():，命中后进入对应处理分支
        from app.core.errors import BadRequestError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise BadRequestError("消息不能为空")  # 抛出异常：BadRequestError("消息不能为空")，中止当前流程并向上层传播

    # 1) 会话：无则按首问建会话，标题取问题前 24 字
    if session_id:
        session = chat_repo.get_session(db, session_id, user_id)  # 设定 会话：操作人标识
        if not session:  # 条件判定：会话，命中后进入对应处理分支
            from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
            raise NotFoundError("会话不存在")  # 抛出异常：NotFoundError("会话不存在")，中止当前流程并向上层传播
        if context:  # 条件判定：context:，命中后进入对应处理分支
            session = chat_repo.update_session(db, session_id, user_id,  # 设定 会话：操作人标识
                                               context={**session.get("context", {}), **context})  # 设定 context：会话
    else:  # 兜底分支：上述条件均未命中时执行
        session = chat_repo.create_session(  # 设定 会话：会话
            db, user_id=user_id, title=message.strip()[:24], context=context)  # 设定 操作人标识：操作人标识、标题
        session_id = session["id"]  # 设定 session_id：会话

    # 2) 用户消息落库
    chat_repo.add_message(db, session_id=session_id, role="user", content=message.strip())

    # 3) 意图识别 + 确定性检索
    history = chat_repo.recent_messages(db, session_id, turns=6)
    intent = chat_tools.detect_intent(message, context) # 调用 detect_intent：执行对应业务步骤
    tool = chat_tools.run_tool(intent, db, message, session.get("maxClearance", 3), context)  # 设定 tool：会话

    # 4) 事实锚定型问题固定走确定性事实回显，避免模型改写数字或做错误加总；
    #    开放式综合问答才交给模型组织语言（失败自动降级）
    deterministic_intents = {"stats", "document", "view", "link", "term", "evidence", "statement"}  # 结构化事实意图（含规定级条令条目）
    channel = "rule"  # 默认规则通道
    if intent in deterministic_intents:  # 精准事实类直接回显检索事实
        text = _deterministic_answer(message, tool, intent)  # 确定性事实文本
    else:  # 开放式问题尝试模型组织
        try:  # 进入异常保护块，捕获下游依赖或数据异常
            text, channel = _organize_with_model(message, tool, history[:-1]) # 调用 _organize_with_model：执行对应业务步骤
        except Exception as exc:  # noqa: BLE001 - 任何模型异常都降级
            logger.warning("对话助手模型组织失败，降级确定性文本: %s", exc) # 调用 warning：执行对应业务步骤
            text = _deterministic_answer(message, tool, intent) # 调用 _deterministic_answer：执行对应业务步骤
            channel = "rule"  # 设定 channel：规则通道

    # 5) M20 事实保真：逐句锚定到原文；低保真度自动降级为原文回显
    grounding = chat_grounding.ground_answer(text, tool, intent)
    has_content = bool(tool.get("text") or tool.get("items"))  # 设定 has_content：数据条目
    no_facts = grounding.get("factCount", 0) == 0 # 调用 get：按键读取字段值
    if channel == "ollama" and (chat_grounding.should_degrade(grounding) or (has_content and no_facts)):  # 条件判定：channel == "ollama" and (chat_grounding.shoul，命中后进入对应处理分支
        logger.warning( # 调用 warning：执行对应业务步骤
            "模型回答保真度=%.2f（事实数=%d）不可信，降级为确定性原文回显", # 传入 "模型回答保真度 参数
            grounding["fidelity"], grounding.get("factCount", 0), # 调用 get：按键读取字段值
        )
        text = _deterministic_answer(message, tool, intent) # 调用 _deterministic_answer：执行对应业务步骤
        channel = "rule"  # 设定 channel：规则通道
        grounding = chat_grounding.ground_answer(text, tool, intent) # 调用 ground_answer：执行对应业务步骤

    # 6) assistant 消息落库（含逐句证据）
    dto = chat_repo.add_message(
        db, session_id=session_id, role="assistant", content=text, intent=intent,  # 设定 db, session_id：角色
        tool_calls=[{"type": tool.get("type"), "title": tool.get("title"),  # 设定 tool_calls：标题
                     "total": tool.get("total", 0)}],  # 处理总条数
        citations=tool.get("citations", []), # 调用 get：按键读取字段值
        evidence=_evidence_payload(grounding),  # 设定 证据锚点：证据锚点
    )
    dto["sessionId"] = session_id # 传入或设定 对应字段：按业务契约赋值
    dto["channel"] = channel # 传入 dto["channel"] 参数
    dto["intentLabel"] = chat_tools.INTENT_LABELS.get(intent, intent) # 调用 get：按键读取字段值
    dto["fidelity"] = grounding.get("fidelity", 1.0) # 调用 get：按键读取字段值
    return dto # 返回当前计算或渲染结果

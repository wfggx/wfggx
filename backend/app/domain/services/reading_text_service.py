"""先译后抽的阅读文本解析（M39）。

设计契约：
- 原文段落与证据锚点（para_id / page_no）永远是唯一事实来源，不改写；
- 开启「先译后抽」时，仅对确有真实模型或人工校对译文的段落采用中文译文
  参与术语对齐与要素抽取，其余段落仍按原文处理，不静默混用低置信规则译文；
- 译文末尾的「待人工校对」标记属于界面提示，进入语义扫描前必须剥离。
"""
from __future__ import annotations  # 延迟注解求值，降低导入开销

import re  # 归一文本与识别中文

from sqlalchemy import text  # 执行受控 SQL
from sqlalchemy.orm import Session  # 会话类型

from app.infrastructure.repositories import document_repo  # 读取段落仓储

_MARKERS = (  # 界面提示标记，不参与语义扫描
    "【AI译文·待人工校对】",  # 真实模型译文标记
    "【规则译文·待人工校对】",  # 规则译文标记
    "[rule translation - review required]",  # 英文规则译文标记
)
_TRUSTED_CHANNELS = {"ollama", "cloud", "manual"}  # 可用于中文对齐的译文通道


def has_cjk(value: str | None) -> bool:
    """判断文本是否含真实汉字。"""
    return bool(re.search(r"[\u3400-\u9fff]", str(value or "")))  # 命中汉字即真中文


def clean_translation(value: str | None) -> str:
    """剥离校对提示标记与首尾空白，返回纯译文正文。"""
    out = str(value or "")  # 转字符串
    for marker in _MARKERS:  # 逐项剥离提示标记
        out = out.replace(marker, "")  # 删除标记
    return out.strip()  # 返回清洗结果


def effective_paragraphs(db: Session, version_id: int, *, prefer_zh: bool = False) -> list[dict]:
    """返回用于语义扫描的段落列表；prefer_zh=True 时优先采用可信中文译文。

    每个段落始终保留原始 id/page_no，用于证据锚定；采用译文时额外给出
    sourceText（原文）与 textLang/textChannel，便于前端和审计追溯。
    """
    paragraphs, _ = document_repo.list_paragraphs(db, version_id, None, 10000, 0)  # 读取原文段落
    if not prefer_zh or not paragraphs:  # 未开启译文先行或无段落
        return paragraphs  # 直接返回原文段落

    rows = db.execute(  # 读取中文译文
        text("SELECT para_id, translated_text, channel, method, status, confidence "
             "FROM translation WHERE version_id=:v AND target_lang='zh' AND translated_text IS NOT NULL"),
        {"v": int(version_id)},  # 绑定版本
    ).mappings().all()  # 取得译文行
    by_para = {int(r["para_id"]): dict(r) for r in rows}  # 按段落建立索引

    result: list[dict] = []  # 输出列表
    for p in paragraphs:  # 逐段决定阅读文本
        tr = by_para.get(int(p["id"]))  # 查找对应译文
        if tr:  # 有译文
            zh = clean_translation(tr.get("translated_text"))  # 清洗译文
            channel = str(tr.get("channel") or "")  # 译文通道
            method = str(tr.get("method") or "")  # 生成方式
            status = str(tr.get("status") or "")  # 校对状态
            conf = float(tr.get("confidence") or 0)  # 置信度
            trusted = (  # 可信译文判定
                channel in _TRUSTED_CHANNELS  # 真实模型或人工译文
                or status == "approved"  # 人工批准
                or (method == "rule" and conf >= 0.60 and has_cjk(zh))  # 规则译文达阈值且确有中文
            )
            if trusted and has_cjk(zh) and zh != str(p.get("text") or "").strip():  # 可用中文译文
                result.append({  # 保留原文证据锚点，仅替换扫描文本
                    **p,  # 原有段落字段
                    "text": zh,  # 语义扫描采用中文译文
                    "sourceText": p.get("text"),  # 保留英文原文
                    "textLang": "zh",  # 标记中文阅读文本
                    "textChannel": channel or method,  # 译文通道留痕
                })  # 加入结果
                continue  # 进入下一段
        result.append({**p, "textLang": "en"})  # 无可信译文则使用原文
    return result  # 返回有效段落

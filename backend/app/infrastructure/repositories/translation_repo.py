"""译文管理仓储：译文列表 / 写入 / 更新 / 查询。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.infrastructure.repositories.repo_common import _now  # 引入 app.infrastructure.repositories.repo_common：提供本模块所需的基础能力


def _translation_dto(t: dict) -> dict: # 调用 _translation_dto：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "id": t["id"], "documentId": t["document_id"], "versionId": t.get("version_id"),  # 处理文档归属、版本归属、文档标识、版本标识
        "paraId": t.get("para_id"), "sourceLang": t["source_lang"], # 映射 paraId → t.get("para_id"), "sourceLang": t["source_lang"]，用于筛选与中文展示
        "targetLang": t["target_lang"], "sourceText": t["source_text"], # 映射 targetLang → t["target_lang"], "sourceText": t["source_text"]，用于筛选与中文展示
        "translatedText": t["translated_text"], "method": t["method"], # 映射 translatedText → t["translated_text"], "method": t["method"]，用于筛选与中文展示
        "channel": t.get("channel") or "rule",  # 处理规则通道
        "degradedFrom": json.loads(t.get("degraded_from") or "[]"), # 映射 degradedFrom → json.loads(t.get("degraded_from") or "[]")，用于筛选与中文展示
        "model": t.get("model"),  # 处理模型
        "confidence": t.get("confidence"), "status": t["status"],  # 处理置信度、状态
        "createdAt": t["created_at"],  # 处理创建时间
    }


def list_translations(db: Session, document_id: int, target_lang: str | None,  # 定义 list_translations：文档归属
                      limit: int, offset: int, max_clearance: int) -> tuple[list[dict], int]:  # 处理最高密级权限、偏移量、分页上限
    where = "t.document_id=:d AND d.classification <= :mc"  # 设定 where：密级、文档归属
    params: dict[str, Any] = {"d": document_id, "mc": max_clearance}  # 设定 请求参数：最高密级权限、文档归属
    if target_lang:  # 条件判定：target_lang:，命中后进入对应处理分支
        where += " AND t.target_lang=:tl" # 传入 where + 参数
        params["tl"] = target_lang  # 设定 请求参数：请求参数
    total = db.execute(  # 设定 总条数：总条数
        text(f"SELECT COUNT(*) FROM translation t JOIN document d ON d.id=t.document_id WHERE {where}"),  # 设定 译文、浏览器文档对象：文档归属
        params,  # 处理请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(f"SELECT t.* FROM translation t JOIN document d ON d.id=t.document_id "  # 设定 译文、浏览器文档对象：文档归属
             f"WHERE {where} ORDER BY t.id LIMIT :lim OFFSET :off"), # 按业务契约完成当前步骤处理
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [_translation_dto(dict(r)) for r in rows], total  # 返回总条数，作为本步骤输出


def upsert_translation(db: Session, *, document_id: int, version_id: int | None,  # 定义 upsert_translation：文档归属、版本归属
                       para_id: int, source_lang: str, target_lang: str, # 字段 para_id，定义数据结构契约
                       source_text: str, translated_text: str, method: str, # 字段 source_text，定义数据结构契约
                       confidence: float | None, user_id: int,  # 处理置信度、操作人标识
                       channel: str = "rule", degraded_from: list | None = None,  # 设定 channel: str：规则通道
                       model: str | None = None) -> int:  # 设定 模型：模型
    now = _now() # 调用 _now：执行对应业务步骤
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text(  # 处理text(
            "INSERT INTO translation(document_id,version_id,para_id,source_lang,target_lang,"  # 处理文档归属、译文、版本归属
            "source_text,translated_text,method,confidence,status,created_by,created_at,updated_at,"  # 处理置信度、创建时间、更新时间、状态
            "channel,degraded_from,model) "  # 处理模型
            "VALUES(:d,:v,:p,:sl,:tl,:st,:tt,:m,:cf,'draft',:u,:ca,:ua,:ch,:df,:md) "  # 处理草稿
            "ON CONFLICT(version_id,para_id,target_lang) DO UPDATE SET "  # 处理版本归属
            "translated_text=excluded.translated_text, source_text=excluded.source_text," # 传入或设定 对应字段：按业务契约赋值
            "method=excluded.method, confidence=excluded.confidence, updated_at=excluded.updated_at,"  # 设定 "method：置信度、更新时间
            "channel=excluded.channel, degraded_from=excluded.degraded_from, model=excluded.model"  # 设定 "channel：模型
        ),
        {"d": document_id, "v": version_id, "p": para_id, "sl": source_lang,  # 处理文档归属、版本归属
         "tl": target_lang, "st": source_text, "tt": translated_text, "m": method, # 映射 tl → target_lang, "st": source_text, "tt": translated_text, "m": method，用于筛选与中文展示
         "cf": confidence, "u": user_id, "ca": now, "ua": now,  # 处理置信度、操作人标识
         "ch": channel, "df": json.dumps(degraded_from or [], ensure_ascii=False), "md": model}, # 映射 ch → channel, "df": json.dumps(degraded_from or [], ensure_ascii=False), "md": model}，用于筛选与中文展示
    )
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM translation WHERE version_id=:v AND para_id=:p AND target_lang=:tl"),  # 设定 译文、版本归属：译文、版本归属
        {"v": version_id, "p": para_id, "tl": target_lang},  # 处理版本归属
    ).first() # 调用 first：执行对应业务步骤
    return int(row[0]) # 调用 int：转换为整数


def update_translation(db: Session, document_id: int, translation_id: int,  # 定义 update_translation：文档归属
                       translated_text: str, status: str | None) -> dict | None:  # 处理状态
    sets = "translated_text=:t, updated_at=:ua"  # 设定 sets：更新时间
    params: dict[str, Any] = {"t": translated_text, "ua": _now(), "id": translation_id, "d": document_id}  # 设定 请求参数：文档归属
    if status:  # 条件判定：状态，命中后进入对应处理分支
        sets += ", status=:s"  # 设定 sets +：状态
        params["s"] = status  # 设定 请求参数：状态
    db.execute(text(f"UPDATE translation SET {sets} WHERE id=:id AND document_id=:d"), params)  # 写入数据库：文档归属、译文、请求参数
    row = db.execute(text("SELECT * FROM translation WHERE id=:id"), {"id": translation_id}).mappings().first()  # 设定 row：译文
    return _translation_dto(dict(row)) if row else None # 调用 dict：执行对应业务步骤


def get_translation(db: Session, translation_id: int, max_clearance: int) -> dict | None:  # 定义 get_translation：最高密级权限
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT t.* FROM translation t JOIN document d ON d.id=t.document_id "  # 设定 译文、浏览器文档对象：文档归属
             "WHERE t.id=:id AND d.classification <= :mc"),  # 设定 "WHERE t.id：密级
        {"id": translation_id, "mc": max_clearance},  # 处理最高密级权限
    ).mappings().first() # 调用 first：执行对应业务步骤
    return _translation_dto(dict(row)) if row else None # 调用 dict：执行对应业务步骤


def compare_segments(db: Session, document_id: int, target_lang: str | None,  # 定义 compare_segments：文档归属
                     limit: int, offset: int, max_clearance: int) -> tuple[list[dict], int]:  # 处理最高密级权限、偏移量、分页上限
    """逐段对照：以段落为骨架 LEFT JOIN 译文，按页码/段序对齐。

    每条返回 sourceText（原文）与 translatedText（译文或空），并带译文 id/status/channel，
    便于前端左右对照、逐段校对批准。未生成译文的段落也会返回（translatedText=None）。
    """
    doc = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM document WHERE id=:d AND deleted_at IS NULL AND classification <= :mc"),  # 设定 浏览器文档对象：密级、软删除时间
        {"d": document_id, "mc": max_clearance},  # 处理最高密级权限、文档归属
    ).first() # 调用 first：执行对应业务步骤
    if not doc:  # 条件判定：not doc:，命中后进入对应处理分支
        return [], 0 # 返回当前计算或渲染结果
    v = db.execute( # 调用 execute：执行数据库语句
        text("SELECT id FROM document_version WHERE document_id=:d "  # 设定 文档版本表、文档归属：文档版本表、文档归属
             "ORDER BY version_no DESC, id DESC LIMIT 1"), {"d": document_id}  # 处理文档归属
    ).first() # 调用 first：执行对应业务步骤
    if not v:  # 条件判定：not v:，命中后进入对应处理分支
        return [], 0 # 返回当前计算或渲染结果
    version_id = int(v[0])  # 设定 版本归属：版本归属
    lang = target_lang or "zh" # 设定 lang：保存当前步骤处理结果
    total = db.execute(  # 设定 总条数：总条数
        text("SELECT COUNT(*) FROM paragraph WHERE version_id=:v"), {"v": version_id}  # 接收版本归属入参，供本步骤按该维度处理
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "SELECT p.id AS para_id, p.page_no, p.para_index, p.text AS source_text, " # 按业务契约完成当前步骤处理
            "       t.id AS trans_id, t.translated_text, t.status, t.channel, t.method, "  # 处理状态
            "       t.confidence, t.degraded_from, t.target_lang, t.source_lang "  # 处理置信度
            "FROM paragraph p " # 按业务契约完成当前步骤处理
            "LEFT JOIN translation t ON t.para_id=p.id AND t.version_id=p.version_id "  # 设定 译文：版本归属
            "   AND t.target_lang=:tl " # 传入或设定 对应字段：按业务契约赋值
            "WHERE p.version_id=:v ORDER BY p.page_no, p.para_index LIMIT :lim OFFSET :off"  # 设定 版本归属：版本归属
        ),
        {"v": version_id, "tl": lang, "lim": limit, "off": offset},  # 处理版本归属、偏移量、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    items = []  # 设定 数据条目：数据条目
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        items.append({  # 处理数据条目
            "paraId": d["para_id"], "pageNo": d["page_no"], "paraIndex": d["para_index"], # 映射 paraId → d["para_id"], "pageNo": d["page_no"], "paraIndex": d["para_index"]，用于筛选与中文展示
            "sourceText": d["source_text"], # 映射 sourceText → d["source_text"]，用于筛选与中文展示
            "translationId": d["trans_id"], # 映射 translationId → d["trans_id"]，用于筛选与中文展示
            "translatedText": d["translated_text"], # 映射 translatedText → d["translated_text"]，用于筛选与中文展示
            "status": d["status"] or "missing",  # 处理状态
            "channel": d["channel"] or "rule",  # 处理规则通道
            "method": d["method"], # 映射 method → d["method"]，用于筛选与中文展示
            "confidence": d["confidence"],  # 处理置信度
            "degradedFrom": json.loads(d["degraded_from"] or "[]"), # 映射 degradedFrom → json.loads(d["degraded_from"] or "[]")，用于筛选与中文展示
            "targetLang": lang, "sourceLang": d["source_lang"], # 映射 targetLang → lang, "sourceLang": d["source_lang"]，用于筛选与中文展示
        })
    return items, total  # 返回数据条目、总条数，作为本步骤输出

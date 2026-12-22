"""抽取仓储：extraction_job / extraction_result / evidence 数据访问。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


# ---------------- job ----------------

def get_job_by_key(db: Session, key: str) -> dict | None: # 调用 get_job_by_key：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT * FROM extraction_job WHERE idempotency_key=:k"), {"k": key}  # 设定 幂等键、抽取任务表：幂等键、抽取任务表
    ).mappings().first() # 调用 first：执行对应业务步骤
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def get_job(db: Session, job_id: int) -> dict | None: # 调用 get_job：执行对应业务步骤
    row = db.execute(text("SELECT * FROM extraction_job WHERE id=:id"), {"id": job_id}).mappings().first()  # 设定 row：抽取任务表
    return dict(row) if row else None # 调用 dict：执行对应业务步骤


def create_job(db: Session, *, document_id: int, version_id: int, key: str,  # 定义 create_job：文档归属、版本归属
               source_range: dict, params: dict) -> dict:  # 处理请求参数
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO extraction_job(document_id,version_id,status,idempotency_key,"  # 处理幂等键、抽取任务表、文档归属、版本归属、状态
            "source_range_json,params_json,progress_json,degraded_from_json,created_at) "  # 处理创建时间
            "VALUES(:d,:v,'pending',:k,:sr,:pj,:pg,'[]',:ca)" # 调用 VALUES：执行对应业务步骤
        ),
        {"d": document_id, "v": version_id, "k": key,  # 处理文档归属、版本归属
         "sr": json.dumps(source_range, ensure_ascii=False), # 映射 sr → json.dumps(source_range, ensure_ascii=False)，用于筛选与中文展示
         "pj": json.dumps(params, ensure_ascii=False),  # 设定 请求参数：请求参数
         "pg": json.dumps({"total": 0, "done": 0, "failed": 0}), "ca": _now()},  # 处理总条数
    )
    return get_job(db, r.lastrowid)  # type: ignore[return-value]


def update_job(db: Session, job_id: int, **fields: Any) -> None: # 调用 update_job：执行对应业务步骤
    allowed = {"status", "channel_used", "degraded_from_json", "progress_json",  # 设定 allowed：状态
               "error_json", "started_at", "finished_at"} # 按业务契约完成当前步骤处理
    sets, params = [], {"id": job_id}  # 设定 请求参数：请求参数
    for k, v in fields.items():  # 遍历处理：数据条目，逐项执行下方逻辑
        if k in allowed:  # 条件判定：k in allowed:，命中后进入对应处理分支
            sets.append(f"{k}=:{k}") # 调用 append：追加条目到集合
            params[k] = v  # 设定 请求参数：请求参数
    if sets:  # 条件判定：sets:，命中后进入对应处理分支
        db.execute(text(f"UPDATE extraction_job SET {','.join(sets)} WHERE id=:id"), params)  # 写入数据库：抽取任务表、请求参数


# ---------------- result ----------------

def insert_result(db: Session, *, job_id: int, para_id: int, source_channel: str,  # 定义 insert_result：抽取通道
                  provider: str | None, confidence: float | None, payload: dict,  # 处理置信度、结构化载荷
                  conforms: bool, violations: list[dict]) -> int:  # 处理校核违规项、七要素合规校验
    r = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            "INSERT INTO extraction_result(job_id,para_id,source_channel,provider,confidence,"  # 处理抽取候选结果表、抽取通道、置信度
            "payload_json,conforms,violations_json,review_status,created_at) "  # 处理复核状态、创建时间、七要素合规校验
            "VALUES(:j,:p,:sc,:pv,:cf,:pl,:co,:vj,'pending',:ca)" # 调用 VALUES：执行对应业务步骤
        ),
        {"j": job_id, "p": para_id, "sc": source_channel, "pv": provider, "cf": confidence,  # 处理抽取通道、置信度
         "pl": json.dumps(payload, ensure_ascii=False), "co": int(conforms),  # 设定 结构化载荷：七要素合规校验
         "vj": json.dumps(violations, ensure_ascii=False), "ca": _now()},  # 设定 校核违规项：校核违规项
    )
    return r.lastrowid # 返回当前计算或渲染结果


def insert_evidence(db: Session, *, result_id: int, para_id: int, quote: str, # 调用 insert_evidence：执行对应业务步骤
                    char_start: int, char_end: int, page_no: int, source_hash: str) -> None:  # 处理字符起始偏移、字符结束偏移
    import hashlib  # 引入 hashlib：提供本模块所需的基础能力
    h = source_hash or hashlib.sha256(quote.encode("utf-8")).hexdigest() # 调用 hexdigest：执行对应业务步骤
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text(  # 处理text(
            "INSERT INTO evidence(result_id,paragraph_id,quote,char_start,char_end,page_no,"  # 处理字符起始偏移、证据锚点、字符结束偏移
            "source_hash,created_at) VALUES(:r,:p,:q,:cs,:ce,:pn,:sh,:ca)"  # 处理创建时间
        ),
        {"r": result_id, "p": para_id, "q": quote, "cs": char_start, "ce": char_end,  # 处理字符起始偏移、字符结束偏移
         "pn": page_no, "sh": h, "ca": _now()}, # 映射 pn → page_no, "sh": h, "ca": _now()}，用于筛选与中文展示
    )


def list_results(db: Session, job_id: int, conforms: int | None, review_status: str | None,  # 定义 list_results：复核状态、七要素合规校验
                 limit: int, offset: int) -> tuple[list[dict], int]:  # 处理偏移量、分页上限
    where = "r.job_id=:j" # 设定 where：保存当前步骤处理结果
    params: dict[str, Any] = {"j": job_id}  # 设定 请求参数：请求参数
    if conforms is not None:  # 条件判定：七要素合规校验，命中后进入对应处理分支
        where += " AND r.conforms=:co"  # 设定 where +：七要素合规校验
        params["co"] = conforms  # 设定 请求参数：七要素合规校验
    if review_status:  # 条件判定：复核状态，命中后进入对应处理分支
        where += " AND r.review_status=:rs"  # 设定 where +：复核状态
        params["rs"] = review_status  # 设定 请求参数：复核状态
    total = db.execute(  # 设定 总条数：总条数
        text(f"SELECT COUNT(*) FROM extraction_result r WHERE {where}"), params  # 处理抽取候选结果表、请求参数
    ).scalar_one() # 调用 scalar_one：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text(  # 处理text(
            f"SELECT r.*, p.page_no AS page_no, p.text AS para_text " # 按业务契约完成当前步骤处理
            f"FROM extraction_result r LEFT JOIN paragraph p ON p.id=r.para_id "  # 设定 抽取候选结果表：抽取候选结果表
            f"WHERE {where} ORDER BY r.id LIMIT :lim OFFSET :off" # 按业务契约完成当前步骤处理
        ),
        {**params, "lim": limit, "off": offset},  # 处理偏移量、请求参数、分页上限
    ).mappings().all() # 调用 all：执行对应业务步骤
    return [dict(r) for r in rows], total  # 返回总条数，作为本步骤输出

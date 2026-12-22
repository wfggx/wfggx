"""术语定向抽取仓储：抽取任务生命周期 + 候选结果查询。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力
from typing import Any  # 引入 typing：提供本模块所需的基础能力

from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.infrastructure.repositories.repo_common import _now  # 引入 app.infrastructure.repositories.repo_common：提供本模块所需的基础能力


def create_term_job(db: Session, *, document_id: int, version_id: int,  # 定义 create_term_job：文档归属、版本归属
                    term_count: int, params: dict, user_id: int) -> int:  # 处理操作人标识、请求参数
    r = db.execute( # 调用 execute：执行数据库语句
        text("INSERT INTO term_extraction_job(document_id,version_id,status,term_count,"  # 处理文档归属、版本归属、状态
             "params_json,created_by,created_at) VALUES(:d,:v,'running',:tc,:p,:u,:ca)"),  # 处理创建时间
        {"d": document_id, "v": version_id, "tc": term_count,  # 处理文档归属、版本归属
         "p": json.dumps(params, ensure_ascii=False), "u": user_id, "ca": _now()},  # 设定 请求参数：操作人标识
    )
    return r.lastrowid # 返回当前计算或渲染结果


def set_term_job_extraction_id(db: Session, job_id: int, extraction_job_id: int, # 调用 set_term_job_extraction_id：执行对应业务步骤
                               params: dict) -> None:  # 处理请求参数
    """回填术语任务关联的抽取 job id（结果容器），供结果查询/提升精确定位。"""
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE term_extraction_job SET params_json=:p WHERE id=:id"), # 调用 text：执行对应业务步骤
        {"p": json.dumps({**params, "extractionJobId": extraction_job_id}, ensure_ascii=False),  # 设定 请求参数：请求参数
         "id": job_id}, # 映射 id → job_id}，用于筛选与中文展示
    )


def get_term_job_extraction_id(db: Session, job_id: int) -> int | None: # 调用 get_term_job_extraction_id：执行对应业务步骤
    row = db.execute( # 调用 execute：执行数据库语句
        text("SELECT params_json FROM term_extraction_job WHERE id=:id"), {"id": job_id} # 调用 text：执行对应业务步骤
    ).first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    try:  # 进入异常保护块，捕获下游依赖或数据异常
        params = json.loads(row[0] or "{}")  # 设定 请求参数：请求参数
    except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
        return None # 返回当前计算或渲染结果
    val = params.get("extractionJobId")  # 设定 val：请求参数
    return int(val) if val else None # 调用 int：转换为整数


def finish_term_job(db: Session, job_id: int, *, candidate_count: int, # 调用 finish_term_job：执行对应业务步骤
                    instance_count: int, status: str = "done") -> None:  # 设定 状态：状态
    db.execute(  # 执行数据库：按业务条件操作真实数据
        text("UPDATE term_extraction_job SET status=:s, candidate_count=:c, instance_count=:i, "  # 设定 状态：状态
             "finished_at=:f WHERE id=:id"), # 传入 "finished_at 参数
        {"s": status, "c": candidate_count, "i": instance_count, "f": _now(), "id": job_id},  # 处理状态
    )


def get_term_job(db: Session, job_id: int) -> dict | None: # 调用 get_term_job：执行对应业务步骤
    row = db.execute(text("SELECT * FROM term_extraction_job WHERE id=:id"), {"id": job_id}).mappings().first() # 调用 first：执行对应业务步骤
    if not row:  # 条件判定：not row:，命中后进入对应处理分支
        return None # 返回当前计算或渲染结果
    d = dict(row) # 调用 dict：执行对应业务步骤
    return { # 返回当前计算或渲染结果
        "id": d["id"], "documentId": d["document_id"], "versionId": d["version_id"],  # 处理文档归属、版本归属、文档标识、版本标识
        "status": d["status"], "termCount": d["term_count"],  # 处理状态
        "candidateCount": d["candidate_count"], "instanceCount": d["instance_count"], # 映射 candidateCount → d["candidate_count"], "instanceCount": d["instance_count"]，用于筛选与中文展示
        "createdAt": d["created_at"], "finishedAt": d.get("finished_at"),  # 处理创建时间
    }


def list_term_results(db: Session, job_id: int) -> list[dict]: # 调用 list_term_results：执行对应业务步骤
    rows = db.execute( # 调用 execute：执行数据库语句
        text("SELECT r.*, p.text AS para_text, p.page_no AS page_no, " # 调用 text：执行对应业务步骤
             "(SELECT COUNT(*) FROM evidence e WHERE e.result_id=r.id) AS ev_count "  # 设定 证据锚点：证据锚点
             "FROM extraction_result r LEFT JOIN paragraph p ON p.id=r.para_id "  # 设定 抽取候选结果表：抽取候选结果表
             "WHERE r.job_id=:j ORDER BY r.id"), # 传入 "WHERE r.job_id 参数
        {"j": job_id}, # 按业务契约完成当前步骤处理
    ).mappings().all() # 调用 all：执行对应业务步骤
    items = []  # 设定 数据条目：数据条目
    for r in rows:  # 遍历处理：r in rows:，逐项执行下方逻辑
        d = dict(r) # 调用 dict：执行对应业务步骤
        payload = json.loads(d["payload_json"] or "{}")  # 设定 结构化载荷：结构化载荷
        items.append({  # 处理数据条目
            "id": d["id"], "paraId": d.get("para_id"), "pageNo": d.get("page_no"), # 映射 id → d["id"], "paraId": d.get("para_id"), "pageNo": d.get("page_no")，用于筛选与中文展示
            "label": payload.get("label"), "term": payload.get("term"),  # 处理结构化载荷、中文字段标签映射、运行术语库
            "sourceChannel": d["source_channel"], "provider": d.get("provider"),  # 处理抽取通道
            "confidence": d.get("confidence"), "conforms": bool(d["conforms"]),  # 处理置信度、七要素合规校验
            "reviewStatus": d["review_status"], "evidenceCount": d.get("ev_count", 0),  # 处理复核状态
            "payload": payload,  # 处理结构化载荷
        })
    return items  # 返回数据条目，作为本步骤输出

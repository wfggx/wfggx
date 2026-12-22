"""复核端点（段7）：队列、决策、冲突报告。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import json  # 引入 json：提供本模块所需的基础能力

from fastapi import APIRouter, Depends, Query, Request  # 引入 fastapi：API 路由、依赖注入
from pydantic import BaseModel  # 引入 pydantic：请求/响应模型
from sqlalchemy import text  # 引入 sqlalchemy：提供本模块所需的基础能力
from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.api.deps import CurrentUser, require_role_at_least  # 引入 app.api.deps：提供本模块所需的基础能力
from app.core.errors import ok  # 引入 app.core.errors：提供本模块所需的基础能力
from app.db.session import get_db  # 引入 app.db.session：提供本模块所需的基础能力
from app.domain.services import lifecycle_service, review_service  # 引入 app.domain.services：生命周期服务、候选复核提升服务
from app.infrastructure.repositories import lifecycle_repo, review_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力
from app.schemas.review import ConflictItem, ConflictPage, ReviewQueueItem, ReviewQueuePage  # 引入 app.schemas.review：提供本模块所需的基础能力

router = APIRouter(prefix="/review", tags=["review"])  # 设定 路由：API 路由、复核
conflict_router = APIRouter(prefix="/conflicts", tags=["review"])  # 设定 conflict_router：API 路由、复核


class DecisionBody(BaseModel):  # 定义类 DecisionBody：请求/响应模型
    decision: str # 字段 decision，定义数据结构契约
    note: str | None = None # 接口入参 note，由调用方按契约传入
    changes: dict | None = None # 接口入参 changes，由调用方按契约传入


class ConflictDecisionBody(BaseModel):  # 定义类 ConflictDecisionBody：请求/响应模型
    decision: str # 字段 decision，定义数据结构契约
    note: str | None = None # 接口入参 note，由调用方按契约传入


def _enrich(db: Session, rows: list[dict]) -> dict[int, dict]: # 调用 _enrich：执行对应业务步骤
    """批量补齐候选摘要（业务人员据此决策），按 target_id 分组，避免 N+1。"""
    result_ids = [r["target_id"] for r in rows if r["target_type"] == "extraction_result"]  # 设定 result_ids：抽取候选结果表、关系终点
    instance_ids = [r["target_id"] for r in rows if r["target_type"] == "instance"]  # 设定 instance_ids：关系终点、知识实例
    enriched: dict[int, dict] = {} # 接口入参 enriched，由调用方按契约传入

    if result_ids:  # 条件判定：result_ids:，命中后进入对应处理分支
        marks = ",".join(f":r{i}" for i in range(len(result_ids))) # 调用 len：获取集合长度
        rp = {f"r{i}": v for i, v in enumerate(result_ids)} # 调用 enumerate：带序号遍历集合
        for row in db.execute(  # 遍历处理：row in db.execute(，逐项执行下方逻辑
            text(f"SELECT id, payload_json, confidence, conforms FROM extraction_result "  # 处理抽取候选结果表、置信度、七要素合规校验
                 f"WHERE id IN ({marks})"), rp, # 调用 IN：执行对应业务步骤
        ).mappings().all(): # 调用 all：执行对应业务步骤
            p = {}  # 设定 p：p = {}
            try:  # 进入异常保护块，捕获下游依赖或数据异常
                p = json.loads(row["payload_json"] or "{}") # 调用 loads：解析 JSON 文本为对象
            except (ValueError, TypeError):  # 捕获异常：执行降级或返回明确错误，保证故障可解释
                pass  # 处理pass
            dc = p.get("domainCheck") or {} # 调用 get：按键读取字段值
            enriched[row["id"]] = { # 传入或设定 对应字段：按业务契约赋值
                "label": (p.get("label") or "").strip() or None,  # 处理中文字段标签映射
                "confidence": row["confidence"], "conforms": bool(row["conforms"]),  # 处理置信度、七要素合规校验
                "taskCode": p.get("taskCode") or dc.get("taskCode"), # 映射 taskCode → p.get("taskCode") or dc.get("taskCode")，用于筛选与中文展示
                "domainCoverage": dc.get("coverage"), # 映射 domainCoverage → dc.get("coverage")，用于筛选与中文展示
                "missingRoles": dc.get("missingRoles") or [], # 映射 missingRoles → dc.get("missingRoles") or []，用于筛选与中文展示
            }
        # 证据：一条候选取一条代表性引文 + 计数
        for ev in db.execute(
            text(f"SELECT result_id, quote, page_no FROM evidence "  # 处理证据锚点
                 f"WHERE result_id IN ({marks}) ORDER BY id"), rp, # 调用 IN：执行对应业务步骤
        ).mappings().all(): # 调用 all：执行对应业务步骤
            e = enriched.setdefault(ev["result_id"], {}) # 调用 setdefault：执行对应业务步骤
            e.setdefault("evidenceQuote", (ev["quote"] or "")[:160] or None) # 调用 setdefault：执行对应业务步骤
            e.setdefault("pageNo", ev["page_no"]) # 调用 setdefault：执行对应业务步骤
            e["evidenceCount"] = e.get("evidenceCount", 0) + 1 # 调用 get：按键读取字段值

    if instance_ids:  # 条件判定：instance_ids:，命中后进入对应处理分支
        marks = ",".join(f":i{i}" for i in range(len(instance_ids))) # 调用 len：获取集合长度
        ip = {f"i{i}": v for i, v in enumerate(instance_ids)} # 调用 enumerate：带序号遍历集合
        for row in db.execute(  # 遍历处理：row in db.execute(，逐项执行下方逻辑
            text(f"SELECT id, label, confidence FROM instance WHERE id IN ({marks})"), ip,  # 处理置信度、知识实例、中文字段标签映射
        ).mappings().all(): # 调用 all：执行对应业务步骤
            enriched.setdefault(row["id"], {}).update({ # 调用 update：更新已有记录
                "label": row["label"], "confidence": row["confidence"],  # 处理置信度、中文字段标签映射
            })
    return enriched # 返回当前计算或渲染结果


def _qdto(r: dict, extra: dict | None = None) -> dict: # 调用 _qdto：执行对应业务步骤
    extra = extra or {} # 设定 extra：保存当前步骤处理结果
    return ReviewQueueItem( # 调用 ReviewQueueItem：执行对应业务步骤
        id=r["id"], targetType=r["target_type"], targetId=r["target_id"],  # 设定 id：关系终点
        priority=r["priority"], status=r["status"], classification=r["classification"],  # 设定 priority：密级、状态
        createdAt=r.get("created_at"),  # 设定 createdAt：创建时间
        label=extra.get("label"), evidenceQuote=extra.get("evidenceQuote"),  # 接收中文字段标签映射入参，供本步骤按该维度处理
        pageNo=extra.get("pageNo"), confidence=extra.get("confidence"),  # 设定 pageNo：置信度
        conforms=extra.get("conforms"), evidenceCount=extra.get("evidenceCount", 0),  # 接收七要素合规校验入参，供本步骤按该维度处理
        taskCode=extra.get("taskCode"), domainCoverage=extra.get("domainCoverage"), # 调用 get：按键读取字段值
        missingRoles=extra.get("missingRoles") or [], # 调用 get：按键读取字段值
    ).model_dump(by_alias=True) # 调用 model_dump：执行对应业务步骤


@router.get("/queue")  # 声明装饰器 @router.get：路由
def list_queue( # 调用 list_queue：执行对应业务步骤
    status: str | None = None, page: int = 1, limit: int = 50,  # 设定 状态：分页上限、页码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    rows, total = review_repo.list_queue(db, status, user.max_clearance, limit,  # 设定 总条数：最高密级权限、状态、分页上限
                                         max(0, (page - 1) * limit))  # 执行调用：分页上限、页码
    enriched = _enrich(db, rows) # 调用 _enrich：执行对应业务步骤
    dto = ReviewQueuePage( # 调用 ReviewQueuePage：执行对应业务步骤
        items=[_qdto(r, enriched.get(r["target_id"])) for r in rows],  # 设定 数据条目：关系终点
        total=total, page=page, limit=limit,  # 设定 总条数：总条数、分页上限、页码
    )
    return ok(dto.model_dump(by_alias=True)) # 调用 model_dump：执行对应业务步骤


@router.post("/{target_type}/{target_id}/decision")  # 声明装饰器 @router.post：关系终点、路由
def decide( # 调用 decide：执行对应业务步骤
    target_type: str, target_id: int, body: DecisionBody, request: Request,  # 处理关系终点、HTTP 请求封装、请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    result = review_service.decide(  # 设定 结果：候选复核提升服务
        db, target_type=target_type, target_id=target_id, decision=body.decision,  # 设定 db, target_type：关系终点、请求体
        note=body.note, user_id=user.id, user_name=user.username,  # 设定 note：操作人名称、操作人标识、请求体
        max_clearance=user.max_clearance, changes=body.changes,  # 设定 最高密级权限：最高密级权限、请求体
    )
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(result)  # 返回结果，作为本步骤输出


@conflict_router.get("") # 调用 get：按键读取字段值
def list_conflicts( # 调用 list_conflicts：执行对应业务步骤
    status: str | None = None, page: int = 1, limit: int = 50,  # 设定 状态：分页上限、页码
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("analyst")), # 接口入参 user，由调用方按契约传入
):
    rows, total = lifecycle_repo.list_conflicts(db, status, user.max_clearance, limit,  # 设定 总条数：最高密级权限、状态、分页上限
                                                max(0, (page - 1) * limit))  # 执行调用：分页上限、页码
    items = [ConflictItem(  # 设定 数据条目：数据条目
        id=r["id"], conflictType=r["conflict_type"], subject=r["subject"], # 设定 id：保存当前步骤处理结果
        status=r["status"], difference=r.get("difference"),  # 接收状态入参，供本步骤按该维度处理
        suggestion=r.get("suggestion"), classification=r["classification"],  # 设定 suggestion：密级
    ).model_dump(by_alias=True) for r in rows] # 调用 model_dump：执行对应业务步骤
    return ok(ConflictPage(items=items, total=total, page=page,  # 返回数据条目、总条数、页码，作为本步骤输出
                           limit=limit).model_dump(by_alias=True))  # 接收分页上限入参，供本步骤按该维度处理


@conflict_router.post("/{conflict_id}/decision") # 调用 post：执行对应业务步骤
def decide_conflict( # 调用 decide_conflict：执行对应业务步骤
    conflict_id: int, body: ConflictDecisionBody,  # 处理请求体
    db: Session = Depends(get_db),  # 设定 db: Session：依赖注入
    user: CurrentUser = Depends(require_role_at_least("engineer")), # 接口入参 user，由调用方按契约传入
):
    conflict = lifecycle_repo.get_conflict(db, conflict_id)  # 设定 冲突检测：冲突检测
    if not conflict:  # 条件判定：冲突检测，命中后进入对应处理分支
        from app.core.errors import NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise NotFoundError("冲突报告不存在")  # 抛出异常：NotFoundError("冲突报告不存在")，中止当前流程并向上层传播
    if conflict["classification"] > user.max_clearance:  # 条件判定：密级、最高密级权限、冲突检测，命中后进入对应处理分支
        from app.core.errors import ForbiddenError  # 引入 app.core.errors：提供本模块所需的基础能力
        raise ForbiddenError("无权限")  # 抛出异常：ForbiddenError("无权限")，中止当前流程并向上层传播
    row = lifecycle_repo.decide_conflict(db, conflict_id, body.decision, user.id)  # 设定 row：请求体
    from app.domain.services import audit_service  # 引入 app.domain.services：审计服务
    audit_service.record(db, user.id, user.username, "conflict_decision", "conflict",  # 记录审计：审计服务、冲突检测
                         resource_id=str(conflict_id), after={"decision": body.decision})  # 设定 resource_id：请求体
    db.commit()  # 提交事务，使本次变更与审计记录原子落库
    return ok(row) # 调用 ok：执行对应业务步骤

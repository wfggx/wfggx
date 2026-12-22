"""生命周期服务（段8）：七态编排、发布门禁、审计。

迁移规则（继承七态状态机，见 app.domain.lifecycle）：
- 候选自动跟踪 -> candidate
- 复核 approved -> approved（写 published_at）
- 复核 rejected -> retracted
- 非法迁移 -> ContractViolationError(42200)
"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from datetime import datetime, timezone  # 引入 datetime：提供本模块所需的基础能力

from sqlalchemy.orm import Session  # 引入 sqlalchemy.orm：提供本模块所需的基础能力

from app.core.errors import BadRequestError, ContractViolationError, ConflictError, NotFoundError  # 引入 app.core.errors：提供本模块所需的基础能力
from app.domain import lifecycle  # 引入 app.domain：提供本模块所需的基础能力
from app.domain.services import audit_service, consistency  # 引入 app.domain.services：审计服务
from app.infrastructure.repositories import lifecycle_repo  # 引入 app.infrastructure.repositories：提供本模块所需的基础能力


def _now() -> str: # 调用 _now：执行对应业务步骤
    return datetime.now(timezone.utc).isoformat() # 调用 isoformat：执行对应业务步骤


def track_candidate(db: Session, target_type: str, target_id: int,  # 定义 track_candidate：关系终点
                    meta: dict | None = None) -> dict: # 接口入参 meta，由调用方按契约传入
    """候选自动跟踪：写入 candidate 态（幂等 upsert）。"""
    return lifecycle_repo.upsert( # 调用 upsert：执行对应业务步骤
        db, target_type=target_type, target_id=target_id,  # 设定 db, target_type：关系终点
        status="candidate", meta={"autoTracked": True, **(meta or {})},  # 设定 状态：状态
    )


def upsert(db: Session, *, target_type: str, target_id: int, status: str,  # 定义 upsert：关系终点、状态
           relation_type: str | None = None, related_id: int | None = None, # 接口入参 relation_type，由调用方按契约传入
           effective_from: str | None = None, effective_to: str | None = None, # 接口入参 effective_from，由调用方按契约传入
           user_id: int, user_name: str) -> dict:  # 处理操作人名称、操作人标识
    """PUT upsert 生命周期；校验状态字面值 + 迁移合法性。"""
    if status not in lifecycle.STATES:  # 条件判定：状态，命中后进入对应处理分支
        raise BadRequestError(f"非法生命周期态: {status}")  # 抛出异常：状态，中止当前流程并向上层传播
    current = lifecycle_repo.get(db, target_type, target_id)  # 设定 current：关系终点
    if current:  # 条件判定：current:，命中后进入对应处理分支
        old = current["knowledge_status"] # 设定 old：保存当前步骤处理结果
        _assert_transition(old, status)  # 执行调用：状态
    published_at = _now() if status == "approved" else None  # 设定 published_at：状态
    if status == "deprecated" and effective_to is None:  # 条件判定：状态，命中后进入对应处理分支
        effective_to = _now() # 调用 _now：执行对应业务步骤
    row = lifecycle_repo.upsert( # 调用 upsert：执行对应业务步骤
        db, target_type=target_type, target_id=target_id, status=status,  # 设定 db, target_type：关系终点、状态
        relation_type=relation_type, related_id=related_id, # 设定 relation_type：保存当前步骤处理结果
        effective_from=effective_from, effective_to=effective_to, # 设定 effective_from：保存当前步骤处理结果
        published_at=published_at, reviewer_id=user_id,  # 设定 published_at：复核人标识、操作人标识
        meta={"manual": True}, # 设定 meta：保存当前步骤处理结果
    )
    audit_service.record(db, user_id, user_name, "lifecycle_upsert", target_type,  # 记录审计：审计服务、操作人名称、操作人标识
                         resource_id=str(target_id),  # 设定 resource_id：关系终点
                         before={"status": current["knowledge_status"]} if current else None,  # 设定 before：状态
                         after={"status": status})  # 设定 after：状态
    return row # 返回当前计算或渲染结果


def _assert_transition(old: str, new: str) -> None: # 调用 _assert_transition：执行对应业务步骤
    """校验迁移合法性；同态幂等放行；retracted/deprecated 不可直接跳 approved。"""
    if old == new:  # 条件判定：old == new:，命中后进入对应处理分支
        return  # 处理return
    rule = lifecycle.TRANSITIONS.get(old, {})  # 设定 规则通道：规则通道
    allowed_targets = {v[0] for v in rule.values()}  # 设定 allowed_targets：规则通道
    if new not in allowed_targets:  # 条件判定：new not in allowed_targets:，命中后进入对应处理分支
        raise ContractViolationError(  # 抛出异常：ContractViolationError(，中止当前流程并向上层传播
            f"非法生命周期迁移: {old} -> {new}", # 按业务契约完成当前步骤处理
            violations=[{  # 设定 校核违规项：校核违规项
                "rule": "LIFECYCLE", "severity": "error",  # 处理规则通道
                "target_id": "", "message_zh": f"不允许 {old} 直接迁移到 {new}",  # 处理关系终点
            }],
        )


def on_review_approved(db: Session, target_type: str, target_id: int,  # 定义 on_review_approved：关系终点
                       reviewer_id: int) -> dict:  # 处理复核人标识
    """复核 approved 回调：candidate -> approved 并写 published_at。"""
    current = lifecycle_repo.get(db, target_type, target_id)  # 设定 current：关系终点
    old = current["knowledge_status"] if current else "candidate" # 设定 old：保存当前步骤处理结果
    if old == "approved":  # 条件判定：old == "approved":，命中后进入对应处理分支
        return current  # type: ignore[return-value]
    return lifecycle_repo.upsert( # 调用 upsert：执行对应业务步骤
        db, target_type=target_type, target_id=target_id, status="approved",  # 设定 db, target_type：关系终点、状态
        published_at=_now(), reviewer_id=reviewer_id,  # 设定 published_at：复核人标识
        meta={"autoTracked": True, "fromReview": True}, # 设定 meta：保存当前步骤处理结果
    )


def on_review_rejected(db: Session, target_type: str, target_id: int) -> dict:  # 定义 on_review_rejected：关系终点
    """复核 rejected 回调：-> retracted。"""
    return lifecycle_repo.upsert( # 调用 upsert：执行对应业务步骤
        db, target_type=target_type, target_id=target_id, status="retracted",  # 设定 db, target_type：关系终点、状态
        meta={"fromReview": True}, # 设定 meta：保存当前步骤处理结果
    )


def supersede(db: Session, target_type: str, target_id: int, new_id: int,  # 定义 supersede：关系终点
              user_id: int, user_name: str) -> dict:  # 处理操作人名称、操作人标识
    """approved 被新版本取代 -> superseded（relation_type=supersedes）。"""
    row = lifecycle_repo.upsert( # 调用 upsert：执行对应业务步骤
        db, target_type=target_type, target_id=target_id, status="superseded",  # 设定 db, target_type：关系终点、状态
        relation_type="supersedes", related_id=new_id, reviewer_id=user_id,  # 设定 relation_type：复核人标识、操作人标识
        meta={"supersededBy": new_id}, # 设定 meta：保存当前步骤处理结果
    )
    audit_service.record(db, user_id, user_name, "lifecycle_supersede", target_type,  # 记录审计：审计服务、操作人名称、操作人标识
                         resource_id=str(target_id), after={"supersededBy": new_id})  # 设定 resource_id：关系终点
    return row # 返回当前计算或渲染结果


def publish(db: Session, *, target_type: str, target_id: int,  # 定义 publish：关系终点
            publisher_clearance: int, user_id: int, user_name: str,  # 处理操作人名称、操作人标识
            note: str | None = None) -> dict: # 接口入参 note，由调用方按契约传入
    """版本发布确认：一致性检查五项通过 -> approved + published_at + 审计。

    失败返回 ContractViolationError（422）并携带 violations（阻止发布）。
    """
    lc = lifecycle_repo.get(db, target_type, target_id)  # 设定 lc：关系终点
    if not lc:  # 条件判定：not lc:，命中后进入对应处理分支
        raise NotFoundError("生命周期记录不存在")  # 抛出异常：NotFoundError("生命周期记录不存在")，中止当前流程并向上层传播
    if lc["knowledge_status"] not in ("candidate", "approved", "experimental"):  # 条件判定：lc["knowledge_status"] not in ("candidate", "，命中后进入对应处理分支
        raise ConflictError(f"当前态 {lc['knowledge_status']} 不可发布")  # 抛出异常：ConflictError(f"当前态 {lc['knowledge_status']} 不可发布"，中止当前流程并向上层传播

    # 一致性检查（对 instance 逐项；其它 target 类型只做基础检查）
    report = consistency.ConsistencyReport()
    if target_type == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
        report = consistency.check_instance(db, target_id, publisher_clearance)  # 设定 report：关系终点
    elif lc["knowledge_status"] == "conflicted":  # 条件判定：f lc["knowledge_status"] == "conflicted":，命中后进入对应处理分支
        report.add("conflicted_lifecycle", str(target_id), "生命周期处于 conflicted")  # 执行调用：关系终点

    if not report.passed:  # 条件判定：not report.passed:，命中后进入对应处理分支
        raise ContractViolationError(  # 抛出异常：ContractViolationError(，中止当前流程并向上层传播
            "一致性检查未通过，发布被阻止", # 按业务契约完成当前步骤处理
            violations=[{  # 设定 校核违规项：校核违规项
                "rule": "C10", "severity": "error", "target_id": it["target"],  # 处理关系终点、规则通道
                "message_zh": f"[{it['kind']}] {it['message']}", # 映射 message_zh → f"[{it['kind']}] {it['message']}，用于筛选与中文展示
            } for it in report.issues], # 按业务契约完成当前步骤处理
        )

    row = lifecycle_repo.upsert( # 调用 upsert：执行对应业务步骤
        db, target_type=target_type, target_id=target_id, status="approved",  # 设定 db, target_type：关系终点、状态
        published_at=_now(), reviewer_id=user_id,  # 设定 published_at：复核人标识、操作人标识
        meta={"publishedBy": user_name, "note": note or ""},  # 设定 meta：操作人名称
    )
    if target_type == "instance":  # 条件判定：知识实例，命中后进入对应处理分支
        from app.infrastructure.repositories import instance_repo  # 引入 app.infrastructure.repositories：知识实例仓储
        instance_repo.set_lifecycle_state(db, target_id, "approved")  # 执行调用：知识实例仓储、关系终点
    audit_service.record(db, user_id, user_name, "publish", target_type,  # 记录审计：审计服务、操作人名称、操作人标识
                         resource_id=str(target_id),  # 设定 resource_id：关系终点
                         before={"status": lc["knowledge_status"]},  # 设定 before：状态
                         after={"status": "approved", "published": True})  # 设定 after：状态
    return row # 返回当前计算或渲染结果

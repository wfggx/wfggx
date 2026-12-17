"""生命周期服务（段8）：七态编排、发布门禁、审计。

迁移规则（继承七态状态机，见 app.domain.lifecycle）：
- 候选自动跟踪 -> candidate
- 复核 approved -> approved（写 published_at）
- 复核 rejected -> retracted
- 非法迁移 -> ContractViolationError(42200)
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, ContractViolationError, ConflictError, NotFoundError
from app.domain import lifecycle
from app.domain.services import audit_service, consistency
from app.infrastructure.repositories import lifecycle_repo


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def track_candidate(db: Session, target_type: str, target_id: int,
                    meta: dict | None = None) -> dict:
    """候选自动跟踪：写入 candidate 态（幂等 upsert）。"""
    return lifecycle_repo.upsert(
        db, target_type=target_type, target_id=target_id,
        status="candidate", meta={"autoTracked": True, **(meta or {})},
    )


def upsert(db: Session, *, target_type: str, target_id: int, status: str,
           relation_type: str | None = None, related_id: int | None = None,
           effective_from: str | None = None, effective_to: str | None = None,
           user_id: int, user_name: str) -> dict:
    """PUT upsert 生命周期；校验状态字面值 + 迁移合法性。"""
    if status not in lifecycle.STATES:
        raise BadRequestError(f"非法生命周期态: {status}")
    current = lifecycle_repo.get(db, target_type, target_id)
    if current:
        old = current["knowledge_status"]
        _assert_transition(old, status)
    published_at = _now() if status == "approved" else None
    if status == "deprecated" and effective_to is None:
        effective_to = _now()
    row = lifecycle_repo.upsert(
        db, target_type=target_type, target_id=target_id, status=status,
        relation_type=relation_type, related_id=related_id,
        effective_from=effective_from, effective_to=effective_to,
        published_at=published_at, reviewer_id=user_id,
        meta={"manual": True},
    )
    audit_service.record(db, user_id, user_name, "lifecycle_upsert", target_type,
                         resource_id=str(target_id),
                         before={"status": current["knowledge_status"]} if current else None,
                         after={"status": status})
    return row


def _assert_transition(old: str, new: str) -> None:
    """校验迁移合法性；同态幂等放行；retracted/deprecated 不可直接跳 approved。"""
    if old == new:
        return
    rule = lifecycle.TRANSITIONS.get(old, {})
    allowed_targets = {v[0] for v in rule.values()}
    if new not in allowed_targets:
        raise ContractViolationError(
            f"非法生命周期迁移: {old} -> {new}",
            violations=[{
                "rule": "LIFECYCLE", "severity": "error",
                "target_id": "", "message_zh": f"不允许 {old} 直接迁移到 {new}",
            }],
        )


def on_review_approved(db: Session, target_type: str, target_id: int,
                       reviewer_id: int) -> dict:
    """复核 approved 回调：candidate -> approved 并写 published_at。"""
    current = lifecycle_repo.get(db, target_type, target_id)
    old = current["knowledge_status"] if current else "candidate"
    if old == "approved":
        return current  # type: ignore[return-value]
    return lifecycle_repo.upsert(
        db, target_type=target_type, target_id=target_id, status="approved",
        published_at=_now(), reviewer_id=reviewer_id,
        meta={"autoTracked": True, "fromReview": True},
    )


def on_review_rejected(db: Session, target_type: str, target_id: int) -> dict:
    """复核 rejected 回调：-> retracted。"""
    return lifecycle_repo.upsert(
        db, target_type=target_type, target_id=target_id, status="retracted",
        meta={"fromReview": True},
    )


def supersede(db: Session, target_type: str, target_id: int, new_id: int,
              user_id: int, user_name: str) -> dict:
    """approved 被新版本取代 -> superseded（relation_type=supersedes）。"""
    row = lifecycle_repo.upsert(
        db, target_type=target_type, target_id=target_id, status="superseded",
        relation_type="supersedes", related_id=new_id, reviewer_id=user_id,
        meta={"supersededBy": new_id},
    )
    audit_service.record(db, user_id, user_name, "lifecycle_supersede", target_type,
                         resource_id=str(target_id), after={"supersededBy": new_id})
    return row


def publish(db: Session, *, target_type: str, target_id: int,
            publisher_clearance: int, user_id: int, user_name: str,
            note: str | None = None) -> dict:
    """版本发布确认：一致性检查五项通过 -> approved + published_at + 审计。

    失败返回 ContractViolationError（422）并携带 violations（阻止发布）。
    """
    lc = lifecycle_repo.get(db, target_type, target_id)
    if not lc:
        raise NotFoundError("生命周期记录不存在")
    if lc["knowledge_status"] not in ("candidate", "approved", "experimental"):
        raise ConflictError(f"当前态 {lc['knowledge_status']} 不可发布")

    # 一致性检查（对 instance 逐项；其它 target 类型只做基础检查）
    report = consistency.ConsistencyReport()
    if target_type == "instance":
        report = consistency.check_instance(db, target_id, publisher_clearance)
    elif lc["knowledge_status"] == "conflicted":
        report.add("conflicted_lifecycle", str(target_id), "生命周期处于 conflicted")

    if not report.passed:
        raise ContractViolationError(
            "一致性检查未通过，发布被阻止",
            violations=[{
                "rule": "C10", "severity": "error", "target_id": it["target"],
                "message_zh": f"[{it['kind']}] {it['message']}",
            } for it in report.issues],
        )

    row = lifecycle_repo.upsert(
        db, target_type=target_type, target_id=target_id, status="approved",
        published_at=_now(), reviewer_id=user_id,
        meta={"publishedBy": user_name, "note": note or ""},
    )
    if target_type == "instance":
        from app.infrastructure.repositories import instance_repo
        instance_repo.set_lifecycle_state(db, target_id, "approved")
    audit_service.record(db, user_id, user_name, "publish", target_type,
                         resource_id=str(target_id),
                         before={"status": lc["knowledge_status"]},
                         after={"status": "approved", "published": True})
    return row

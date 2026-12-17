"""七态生命周期状态机（继承设计文档 §第五篇 3 / S9）。

七态字面值：candidate / approved / deprecated / superseded / conflicted / retracted / experimental
迁移规则来自 lifecycle.py L147-151 + 设计决策：
- （无）→ candidate（自动跟踪，meta.autoTracked=true）
- candidate --approved--> approved（写 published_at）
- candidate --rejected--> retracted
- approved --supersede--> superseded（relation_type=supersedes/replaces，指向新版本）
- approved --conflict--> conflicted（建 conflict_report）
- approved --deprecate--> deprecated（记 effective_to）
- experimental --verify--> approved（人工确认）
- 任意 --error--> retracted（审计留痕）

门禁：不允许从 retracted/deprecated 直接跳 approved（须经新版本 candidate 路径）。
"""
from __future__ import annotations

from dataclasses import dataclass

# 七态字面值（与 DDL CHECK 完全一致）
STATES = (
    "candidate", "approved", "deprecated", "superseded",
    "conflicted", "retracted", "experimental",
)

# 合法迁移表：current -> {event -> (target, side_effect)}
TRANSITIONS: dict[str, dict[str, tuple[str, str]]] = {
    "candidate": {
        "approved": ("approved", "写 published_at"),
        "rejected": ("retracted", "复核否决"),
        "error": ("retracted", "发现错误"),
        "approve": ("approved", "写 published_at"),
        "reject": ("retracted", "复核否决"),
        "retract": ("retracted", "复核否决"),
    },
    "approved": {
        "supersede": ("superseded", "relation_type=supersedes/replaces，指向新版本"),
        "conflict": ("conflicted", "建 conflict_report"),
        "deprecate": ("deprecated", "记 effective_to"),
        "error": ("retracted", "发现错误"),
        "retract": ("retracted", "发现错误"),
    },
    "experimental": {
        "verify": ("approved", "人工确认"),
        "approve": ("approved", "人工确认"),
        "error": ("retracted", "发现错误"),
    },
    "conflicted": {
        "resolve": ("approved", "冲突消解"),
        "dismiss": ("retracted", "冲突驳回"),
        "error": ("retracted", "发现错误"),
    },
    "superseded": {
        "error": ("retracted", "发现错误"),
    },
    "deprecated": {
        "error": ("retracted", "发现错误"),
    },
    "retracted": {
        # 终态：只能经新版本 candidate 路径，不允许直接跳出
    },
}

# 禁止直接跳 approved 的源态（门禁）
_NO_DIRECT_APPROVED = {"retracted", "deprecated", "superseded"}


@dataclass(frozen=True)
class TransitionResult:
    allowed: bool
    target: str
    side_effect: str
    reason: str = ""


def normalize_event(decision: str) -> str:
    """把复核决策字面值归一为迁移事件。"""
    mapping = {
        "approved": "approved", "approve": "approved",
        "rejected": "rejected", "reject": "rejected",
    }
    return mapping.get(decision, decision)


def transition(current: str, event: str) -> TransitionResult:
    """计算一次状态迁移；非法迁移返回 allowed=False（调用方转 42200）。"""
    if current not in STATES:
        return TransitionResult(False, current, "", f"未知当前态: {current}")
    evt = normalize_event(event)
    # 门禁：终态/废止态禁止直接 approved
    if evt in ("approved", "verify", "approve") and current in _NO_DIRECT_APPROVED:
        return TransitionResult(
            False, current, "",
            f"不允许从 {current} 直接迁移到 approved，须经新版本 candidate 路径",
        )
    table = TRANSITIONS.get(current, {})
    if evt in table:
        target, effect = table[evt]
        return TransitionResult(True, target, effect)
    # 幂等：同态“approved→approved”允许（文档 S9 迁移映射）
    if current == evt:
        return TransitionResult(True, current, "同态幂等")
    return TransitionResult(False, current, "", f"非法迁移: {current} --{evt}--> ?")


def default_state() -> str:
    """新候选自动跟踪态。"""
    return "candidate"


def is_publishable(state: str) -> bool:
    """只有 approved 态可对外发布为业务可查实例。"""
    return state == "approved"

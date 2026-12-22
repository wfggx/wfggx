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
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from dataclasses import dataclass  # 引入 dataclasses：提供本模块所需的基础能力

# 七态字面值（与 DDL CHECK 完全一致）
STATES = (
    "candidate", "approved", "deprecated", "superseded", # 按业务契约完成当前步骤处理
    "conflicted", "retracted", "experimental", # 按业务契约完成当前步骤处理
)

# 合法迁移表：current -> {event -> (target, side_effect)}
TRANSITIONS: dict[str, dict[str, tuple[str, str]]] = {
    "candidate": { # 映射 candidate → {，用于筛选与中文展示
        "approved": ("approved", "写 published_at"), # 映射 approved → ("approved", "写 published_at")，用于筛选与中文展示
        "rejected": ("retracted", "复核否决"), # 映射 rejected → ("retracted", "复核否决")，用于筛选与中文展示
        "error": ("retracted", "发现错误"), # 映射 error → ("retracted", "发现错误")，用于筛选与中文展示
        "approve": ("approved", "写 published_at"), # 映射 approve → ("approved", "写 published_at")，用于筛选与中文展示
        "reject": ("retracted", "复核否决"), # 映射 reject → ("retracted", "复核否决")，用于筛选与中文展示
        "retract": ("retracted", "复核否决"), # 映射 retract → ("retracted", "复核否决")，用于筛选与中文展示
    },
    "approved": { # 映射 approved → {，用于筛选与中文展示
        "supersede": ("superseded", "relation_type=supersedes/replaces，指向新版本"), # 映射 supersede → ("superseded", "relation_type=supersedes/replaces，指向新版本")，用于筛选与中文展示
        "conflict": ("conflicted", "建 conflict_report"),  # 处理冲突检测
        "deprecate": ("deprecated", "记 effective_to"), # 映射 deprecate → ("deprecated", "记 effective_to")，用于筛选与中文展示
        "error": ("retracted", "发现错误"), # 映射 error → ("retracted", "发现错误")，用于筛选与中文展示
        "retract": ("retracted", "发现错误"), # 映射 retract → ("retracted", "发现错误")，用于筛选与中文展示
    },
    "experimental": { # 映射 experimental → {，用于筛选与中文展示
        "verify": ("approved", "人工确认"), # 映射 verify → ("approved", "人工确认")，用于筛选与中文展示
        "approve": ("approved", "人工确认"), # 映射 approve → ("approved", "人工确认")，用于筛选与中文展示
        "error": ("retracted", "发现错误"), # 映射 error → ("retracted", "发现错误")，用于筛选与中文展示
    },
    "conflicted": { # 映射 conflicted → {，用于筛选与中文展示
        "resolve": ("approved", "冲突消解"), # 映射 resolve → ("approved", "冲突消解")，用于筛选与中文展示
        "dismiss": ("retracted", "冲突驳回"), # 映射 dismiss → ("retracted", "冲突驳回")，用于筛选与中文展示
        "error": ("retracted", "发现错误"), # 映射 error → ("retracted", "发现错误")，用于筛选与中文展示
    },
    "superseded": { # 映射 superseded → {，用于筛选与中文展示
        "error": ("retracted", "发现错误"), # 映射 error → ("retracted", "发现错误")，用于筛选与中文展示
    },
    "deprecated": { # 映射 deprecated → {，用于筛选与中文展示
        "error": ("retracted", "发现错误"), # 映射 error → ("retracted", "发现错误")，用于筛选与中文展示
    },
    "retracted": { # 映射 retracted → {，用于筛选与中文展示
        # 终态：只能经新版本 candidate 路径，不允许直接跳出
    },
}

# 禁止直接跳 approved 的源态（门禁）
_NO_DIRECT_APPROVED = {"retracted", "deprecated", "superseded"}


@dataclass(frozen=True)  # 声明装饰器 @dataclass：冻结不可编辑
class TransitionResult:  # 定义类 TransitionResult：承载领域数据结构与行为
    allowed: bool # 字段 allowed，定义数据结构契约
    target: str # 字段 target，定义数据结构契约
    side_effect: str # 字段 side_effect，定义数据结构契约
    reason: str = "" # 接口入参 reason，由调用方按契约传入


def normalize_event(decision: str) -> str: # 调用 normalize_event：执行对应业务步骤
    """把复核决策字面值归一为迁移事件。"""
    mapping = { # 设定 mapping：保存当前步骤处理结果
        "approved": "approved", "approve": "approved", # 映射 approved → approved", "approve": "approved，用于筛选与中文展示
        "rejected": "rejected", "reject": "rejected", # 映射 rejected → rejected", "reject": "rejected，用于筛选与中文展示
    }
    return mapping.get(decision, decision) # 调用 get：按键读取字段值


def transition(current: str, event: str) -> TransitionResult: # 调用 transition：执行对应业务步骤
    """计算一次状态迁移；非法迁移返回 allowed=False（调用方转 42200）。"""
    if current not in STATES:  # 条件判定：current not in STATES:，命中后进入对应处理分支
        return TransitionResult(False, current, "", f"未知当前态: {current}") # 调用 TransitionResult：执行对应业务步骤
    evt = normalize_event(event) # 调用 normalize_event：执行对应业务步骤
    # 门禁：终态/废止态禁止直接 approved
    if evt in ("approved", "verify", "approve") and current in _NO_DIRECT_APPROVED:
        return TransitionResult( # 调用 TransitionResult：执行对应业务步骤
            False, current, "", # 按业务契约完成当前步骤处理
            f"不允许从 {current} 直接迁移到 approved，须经新版本 candidate 路径", # 按业务契约完成当前步骤处理
        )
    table = TRANSITIONS.get(current, {}) # 调用 get：按键读取字段值
    if evt in table:  # 条件判定：evt in table:，命中后进入对应处理分支
        target, effect = table[evt] # 传入 target, effect 参数
        return TransitionResult(True, target, effect) # 调用 TransitionResult：执行对应业务步骤
    # 幂等：同态“approved→approved”允许（文档 S9 迁移映射）
    if current == evt:
        return TransitionResult(True, current, "同态幂等") # 调用 TransitionResult：执行对应业务步骤
    return TransitionResult(False, current, "", f"非法迁移: {current} --{evt}--> ?") # 调用 TransitionResult：执行对应业务步骤


def default_state() -> str: # 调用 default_state：执行对应业务步骤
    """新候选自动跟踪态。"""
    return "candidate" # 返回当前计算或渲染结果


def is_publishable(state: str) -> bool: # 调用 is_publishable：执行对应业务步骤
    """只有 approved 态可对外发布为业务可查实例。"""
    return state == "approved" # 返回当前计算或渲染结果

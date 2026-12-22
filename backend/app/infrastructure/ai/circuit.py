"""按通道独立熔断器（继承三级降级链：连续3次失败→冷却600s→HALF_OPEN）。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

import threading  # 引入 threading：提供本模块所需的基础能力
import time  # 引入 time：提供本模块所需的基础能力
from dataclasses import dataclass, field  # 引入 dataclasses：提供本模块所需的基础能力


@dataclass # 按业务契约完成当前步骤处理
class CircuitBreaker:  # 定义类 CircuitBreaker：承载领域数据结构与行为
    """线程安全熔断器。CLOSED→OPEN(失败阈值)→HALF_OPEN(冷却后)→CLOSED/OPEN。"""

    failure_threshold: int = 3 # 接口入参 failure_threshold，由调用方按契约传入
    cooldown_seconds: int = 600 # 接口入参 cooldown_seconds，由调用方按契约传入
    _failures: int = field(default=0, init=False) # 接口入参 _failures，由调用方按契约传入
    _opened_at: float = field(default=0.0, init=False) # 接口入参 _opened_at，由调用方按契约传入
    _half_open: bool = field(default=False, init=False) # 接口入参 _half_open，由调用方按契约传入
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False) # 接口入参 _lock，由调用方按契约传入

    @property # 按业务契约完成当前步骤处理
    def state(self) -> str: # 调用 state：执行对应业务步骤
        with self._lock:  # 上下文管理：自动获取并释放资源
            if self._opened_at and not self._half_open:  # 条件判定：self._opened_at and not self._half_open:，命中后进入对应处理分支
                if time.time() - self._opened_at >= self.cooldown_seconds:  # 条件判定：time.time() - self._opened_at >= self.cooldow，命中后进入对应处理分支
                    return "half_open" # 返回当前计算或渲染结果
                return "open" # 返回当前计算或渲染结果
            return "half_open" if self._half_open else "closed" # 返回当前计算或渲染结果

    def allows(self) -> bool: # 调用 allows：执行对应业务步骤
        with self._lock:  # 上下文管理：自动获取并释放资源
            if self._opened_at and not self._half_open:  # 条件判定：self._opened_at and not self._half_open:，命中后进入对应处理分支
                if time.time() - self._opened_at >= self.cooldown_seconds:  # 条件判定：time.time() - self._opened_at >= self.cooldow，命中后进入对应处理分支
                    self._half_open = True # 传入或设定 对应字段：按业务契约赋值
                    return True # 返回当前计算或渲染结果
                return False # 返回当前计算或渲染结果
            return True # 返回当前计算或渲染结果

    def record_success(self) -> None: # 调用 record_success：执行对应业务步骤
        with self._lock:  # 上下文管理：自动获取并释放资源
            self._failures = 0 # 传入 self._failures 参数
            self._opened_at = 0.0 # 传入或设定 对应字段：按业务契约赋值
            self._half_open = False # 传入或设定 对应字段：按业务契约赋值

    def record_failure(self) -> None: # 调用 record_failure：执行对应业务步骤
        with self._lock:  # 上下文管理：自动获取并释放资源
            self._failures += 1 # 传入或设定 对应字段：按业务契约赋值
            if self._half_open or self._failures >= self.failure_threshold:  # 条件判定：self._half_open or self._failures >= self.fai，命中后进入对应处理分支
                self._opened_at = time.time() # 调用 time：执行对应业务步骤
                self._half_open = False # 传入或设定 对应字段：按业务契约赋值
                self._failures = 0 # 传入 self._failures 参数

    def reset(self) -> None: # 调用 reset：执行对应业务步骤
        with self._lock:  # 上下文管理：自动获取并释放资源
            self._failures = 0 # 传入 self._failures 参数
            self._opened_at = 0.0 # 传入或设定 对应字段：按业务契约赋值
            self._half_open = False # 传入或设定 对应字段：按业务契约赋值

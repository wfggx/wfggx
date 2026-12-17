"""按通道独立熔断器（继承三级降级链：连续3次失败→冷却600s→HALF_OPEN）。"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field


@dataclass
class CircuitBreaker:
    """线程安全熔断器。CLOSED→OPEN(失败阈值)→HALF_OPEN(冷却后)→CLOSED/OPEN。"""

    failure_threshold: int = 3
    cooldown_seconds: int = 600
    _failures: int = field(default=0, init=False)
    _opened_at: float = field(default=0.0, init=False)
    _half_open: bool = field(default=False, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    @property
    def state(self) -> str:
        with self._lock:
            if self._opened_at and not self._half_open:
                if time.time() - self._opened_at >= self.cooldown_seconds:
                    return "half_open"
                return "open"
            return "half_open" if self._half_open else "closed"

    def allows(self) -> bool:
        with self._lock:
            if self._opened_at and not self._half_open:
                if time.time() - self._opened_at >= self.cooldown_seconds:
                    self._half_open = True
                    return True
                return False
            return True

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = 0.0
            self._half_open = False

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._half_open or self._failures >= self.failure_threshold:
                self._opened_at = time.time()
                self._half_open = False
                self._failures = 0

    def reset(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = 0.0
            self._half_open = False

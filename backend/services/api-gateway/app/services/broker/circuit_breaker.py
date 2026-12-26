from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class CircuitState:
    failures: int = 0
    opened_until: float = 0.0


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_timeout_sec: int = 30) -> None:
        self.failure_threshold = failure_threshold
        self.reset_timeout_sec = reset_timeout_sec
        self.state = CircuitState()

    def allow(self) -> bool:
        return time.time() >= self.state.opened_until

    def on_success(self) -> None:
        self.state.failures = 0
        self.state.opened_until = 0.0

    def on_failure(self) -> None:
        self.state.failures += 1
        if self.state.failures >= self.failure_threshold:
            self.state.opened_until = time.time() + self.reset_timeout_sec

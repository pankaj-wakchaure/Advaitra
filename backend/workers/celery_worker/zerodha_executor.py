from __future__ import annotations

import random
import time
from collections import deque


class CircuitBreaker:
    def __init__(self, threshold: int = 4, timeout_sec: int = 20):
        self.threshold = threshold
        self.timeout_sec = timeout_sec
        self.failures = 0
        self.open_until = 0.0

    def allow(self) -> bool:
        return time.time() >= self.open_until

    def success(self) -> None:
        self.failures = 0
        self.open_until = 0.0

    def failure(self) -> None:
        self.failures += 1
        if self.failures >= self.threshold:
            self.open_until = time.time() + self.timeout_sec


class RateLimiter:
    def __init__(self, max_calls: int = 8, window_sec: int = 1):
        self.max_calls = max_calls
        self.window_sec = window_sec
        self.calls = deque()

    def acquire(self):
        now = time.time()
        while self.calls and self.calls[0] < now - self.window_sec:
            self.calls.popleft()
        if len(self.calls) >= self.max_calls:
            wait = self.calls[0] + self.window_sec - now
            if wait > 0:
                time.sleep(wait)
        self.calls.append(time.time())


class ZerodhaExecutor:
    def __init__(self):
        self.breaker = CircuitBreaker()
        self.limiter = RateLimiter()

    def execute(self, symbol: str, side: str, qty: int) -> tuple[str, str]:
        if not self.breaker.allow():
            return "REJECTED", "Circuit breaker open"

        self.limiter.acquire()
        retries = 3
        for attempt in range(1, retries + 1):
            try:
                if random.random() < 0.9:
                    self.breaker.success()
                    return "EXECUTED", f"MOCK-{int(time.time() * 1000)}"
                raise RuntimeError("Transient broker rejection")
            except Exception as exc:
                self.breaker.failure()
                if attempt == retries:
                    return "REJECTED", str(exc)
                time.sleep(0.2 * (2 ** attempt))

        return "REJECTED", "Unknown broker failure"

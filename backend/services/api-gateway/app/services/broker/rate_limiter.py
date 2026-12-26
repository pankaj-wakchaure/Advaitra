from __future__ import annotations

import time
from collections import deque


class SlidingWindowRateLimiter:
    def __init__(self, max_calls: int, window_sec: int) -> None:
        self.max_calls = max_calls
        self.window_sec = window_sec
        self.calls: deque[float] = deque()

    def acquire(self) -> None:
        now = time.time()
        cutoff = now - self.window_sec
        while self.calls and self.calls[0] < cutoff:
            self.calls.popleft()

        if len(self.calls) >= self.max_calls:
            sleep_for = self.calls[0] + self.window_sec - now
            if sleep_for > 0:
                time.sleep(sleep_for)

        self.calls.append(time.time())

from __future__ import annotations

import random
import time
from typing import Any

import httpx

from app.config import settings
from app.services.broker.circuit_breaker import CircuitBreaker
from app.services.broker.rate_limiter import SlidingWindowRateLimiter


class ZerodhaClient:
    def __init__(self) -> None:
        self.base_url = settings.zerodha_base_url
        self.api_key = settings.zerodha_api_key
        self.access_token = settings.zerodha_access_token
        self.rate_limiter = SlidingWindowRateLimiter(max_calls=8, window_sec=1)
        self.breaker = CircuitBreaker(failure_threshold=4, reset_timeout_sec=20)

    def place_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not settings.broker_connections_enabled:
            raise RuntimeError("Broker connections are disabled by application configuration.")

        if not self.breaker.allow():
            raise RuntimeError("Zerodha circuit breaker is open")

        self.rate_limiter.acquire()
        retries = 3

        for attempt in range(1, retries + 1):
            try:
                if not self.api_key or not self.access_token:
                    # Safe mock mode until credentials are configured.
                    if random.random() < 0.9:
                        self.breaker.on_success()
                        return {"status": "success", "broker_order_id": f"MOCK-{int(time.time() * 1000)}"}
                    raise RuntimeError("Mock broker transient failure")

                headers = {
                    "X-Kite-Version": "3",
                    "Authorization": f"token {self.api_key}:{self.access_token}",
                }
                with httpx.Client(timeout=8.0) as client:
                    res = client.post(f"{self.base_url}/orders/regular", data=payload, headers=headers)
                res.raise_for_status()
                self.breaker.on_success()
                return {"status": "success", "response": res.json()}
            except Exception:
                self.breaker.on_failure()
                if attempt == retries:
                    raise
                time.sleep((2 ** attempt) * 0.2)

        raise RuntimeError("Unexpected execution path")

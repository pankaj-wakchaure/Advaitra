from __future__ import annotations

import hashlib
import os
import time
from collections import deque
from typing import Any

import httpx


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


class GrowwExecutor:
    def __init__(self):
        self.breaker = CircuitBreaker()
        self.limiter = RateLimiter()

        self.base_url = os.getenv("GROWW_BASE_URL", "https://api.groww.in").rstrip("/")
        self.api_version = os.getenv("GROWW_API_VERSION", "1.0")
        self.api_key = os.getenv("GROWW_API_KEY", "")
        self.api_secret = os.getenv("GROWW_API_SECRET", "")
        self.access_token = os.getenv("GROWW_ACCESS_TOKEN", "")

        self.exchange = os.getenv("MARKET_EXCHANGE", "NSE").upper()
        self.segment = os.getenv("MARKET_SEGMENT", "CASH").upper()

        self.default_product = os.getenv("GROWW_PRODUCT", "MIS").upper()
        self.default_order_type = os.getenv("GROWW_ORDER_TYPE", "MARKET").upper()
        self.default_validity = os.getenv("GROWW_VALIDITY", "DAY").upper()

        self._token_cached_at = 0.0

    def _checksum(self, timestamp: str) -> str:
        return hashlib.sha256(f"{self.api_secret}{timestamp}".encode("utf-8")).hexdigest()

    def _headers(self, token: str) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "X-API-VERSION": self.api_version,
        }

    def _token_headers_with_api_key(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _get_access_token(self) -> str:
        if os.getenv("BROKER_CONNECTIONS_ENABLED", "false").strip().casefold() not in {"1", "true", "yes", "on"}:
            raise RuntimeError("Broker connections are disabled by application configuration.")

        if self.access_token and (time.time() - self._token_cached_at) < 3000:
            return self.access_token

        if self.access_token and not self.api_key:
            # Static token mode.
            self._token_cached_at = time.time()
            return self.access_token

        if not self.api_key or not self.api_secret:
            raise RuntimeError("Groww credentials missing for worker: set GROWW_API_KEY and GROWW_API_SECRET")

        timestamp = str(int(time.time()))
        payload = {
            "key_type": "approval",
            "checksum": self._checksum(timestamp),
            "timestamp": timestamp,
        }

        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/v1/token/api/access",
                json=payload,
                headers=self._token_headers_with_api_key(),
            )
        res.raise_for_status()

        body = res.json()
        token = body.get("token") or body.get("access_token")
        if not token:
            raise RuntimeError(f"Groww token response missing token: {body}")

        self.access_token = str(token)
        self._token_cached_at = time.time()
        return self.access_token

    def _build_order_payload(self, symbol: str, side: str, qty: int) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "trading_symbol": symbol.upper(),
            "quantity": int(qty),
            "validity": self.default_validity,
            "exchange": self.exchange,
            "segment": self.segment,
            "product": self.default_product,
            "order_type": self.default_order_type,
            "transaction_type": side.upper(),
        }

        if self.default_order_type == "MARKET":
            payload["price"] = 0
        return payload

    def execute(self, symbol: str, side: str, qty: int) -> tuple[str, str]:
        if not self.breaker.allow():
            return "REJECTED", "Circuit breaker open"

        retries = 3
        for attempt in range(1, retries + 1):
            try:
                self.limiter.acquire()
                token = self._get_access_token()
                payload = self._build_order_payload(symbol, side, qty)

                with httpx.Client(timeout=15.0) as client:
                    res = client.post(
                        f"{self.base_url}/v1/order/create",
                        json=payload,
                        headers=self._headers(token),
                    )

                if res.status_code in (401, 403) and attempt < retries:
                    self.access_token = ""
                    self._token_cached_at = 0.0
                    raise RuntimeError("Groww auth rejected token")

                res.raise_for_status()
                body = res.json()

                broker_ref = body.get("groww_order_id") or body.get("order_id") or body.get("payload", {}).get("groww_order_id")
                order_status = body.get("order_status") or body.get("status") or "SUCCESS"

                self.breaker.success()
                normalized_status = "EXECUTED" if str(order_status).upper() in {"SUCCESS", "COMPLETE", "COMPLETED", "EXECUTED"} else "QUEUED"
                return normalized_status, str(broker_ref or "GROWW-NO-REF")
            except Exception as exc:
                self.breaker.failure()
                if attempt == retries:
                    return "REJECTED", str(exc)
                time.sleep(0.25 * (2 ** attempt))

        return "REJECTED", "Unknown broker failure"

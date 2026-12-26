from __future__ import annotations

import hashlib
import time
from typing import Any

import httpx

from app.config import settings


class GrowwClient:
    def __init__(self) -> None:
        self.base_url = settings.groww_base_url.rstrip("/")
        self.api_version = settings.groww_api_version
        self.api_key = settings.groww_api_key
        self.api_secret = settings.groww_api_secret
        self.exchange = settings.market_exchange.upper()
        self.segment = settings.market_segment.upper()
        self._cached_token = settings.groww_access_token or ""
        self._cached_token_ts = 0.0

    def _headers(self, token: str) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "X-API-VERSION": self.api_version,
        }

    def _generate_checksum(self, timestamp: str) -> str:
        raw = f"{self.api_secret}{timestamp}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    async def get_access_token(self) -> str:
        if not settings.broker_connections_enabled:
            raise RuntimeError("Broker connections are disabled by application configuration.")

        if self._cached_token and (time.time() - self._cached_token_ts) < 3000:
            return self._cached_token

        if settings.groww_access_token:
            self._cached_token = settings.groww_access_token
            self._cached_token_ts = time.time()
            return self._cached_token

        if not self.api_key or not self.api_secret:
            raise RuntimeError("Groww credentials are missing. Set GROWW_API_KEY and GROWW_API_SECRET.")

        timestamp = str(int(time.time()))
        checksum = self._generate_checksum(timestamp)

        payload = {"key_type": "approval", "checksum": checksum, "timestamp": timestamp}
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(f"{self.base_url}/v1/token/api/access", json=payload, headers=headers)
        res.raise_for_status()

        body = res.json()
        token = body.get("token") or body.get("access_token")
        if not token:
            raise RuntimeError(f"Groww token response missing token: {body}")

        self._cached_token = token
        self._cached_token_ts = time.time()
        return token

    async def get_ltp(self, symbols: list[str]) -> dict[str, float]:
        token = await self.get_access_token()
        exchange_symbols = ",".join([f"{self.exchange}_{s.upper()}" for s in symbols])
        params = {"segment": self.segment, "exchange_symbols": exchange_symbols}

        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.get(f"{self.base_url}/v1/live-data/ltp", params=params, headers=self._headers(token))
        res.raise_for_status()

        data = res.json()
        payload = data.get("payload") or data.get("data") or data

        out: dict[str, float] = {}
        if isinstance(payload, dict):
            for key, value in payload.items():
                symbol = key.split("_")[-1].upper()
                if isinstance(value, dict):
                    ltp = value.get("ltp") or value.get("last_price") or value.get("price")
                else:
                    ltp = value
                if ltp is not None:
                    out[symbol] = float(ltp)
        return out

    async def get_historical_candles(
        self,
        symbol: str,
        start_time: str,
        end_time: str,
        interval_minutes: int = 1440,
    ) -> list[list[float]]:
        token = await self.get_access_token()
        params = {
            "exchange": self.exchange,
            "segment": self.segment,
            "trading_symbol": symbol.upper(),
            "start_time": start_time,
            "end_time": end_time,
            "interval_in_minutes": str(interval_minutes),
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            res = await client.get(f"{self.base_url}/v1/historical/candle/range", params=params, headers=self._headers(token))
        res.raise_for_status()

        body: dict[str, Any] = res.json()
        payload = body.get("payload") or body.get("data") or {}
        candles = payload.get("candles") or []
        return candles


groww_client = GrowwClient()

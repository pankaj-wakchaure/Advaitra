from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from app.config import settings
from app.services.groww_client import groww_client


def _norm_symbol(symbol: str) -> str:
    return symbol.strip().upper().replace("NSE:", "").replace("BSE:", "")


async def fetch_market_candles(symbol: str, days: int = 90) -> dict:
    normalized = _norm_symbol(symbol)
    tz = ZoneInfo(settings.market_timezone)
    end = datetime.now(tz)
    start = end - timedelta(days=days)

    candles = await groww_client.get_historical_candles(
        normalized,
        start.strftime("%Y-%m-%d %H:%M:%S"),
        end.strftime("%Y-%m-%d %H:%M:%S"),
        interval_minutes=1440,
    )

    df = pd.DataFrame(candles, columns=["ts", "open", "high", "low", "close", "volume"])
    if df.empty:
        return {
            "symbol": normalized,
            "exchange": settings.market_exchange,
            "currency": "INR",
            "points": [],
        }

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["close"]).tail(days)

    points = [
        {
            "ts": str(row.ts),
            "open": float(row.open),
            "high": float(row.high),
            "low": float(row.low),
            "close": float(row.close),
            "volume": float(row.volume) if pd.notna(row.volume) else 0.0,
        }
        for row in df.itertuples(index=False)
    ]

    return {
        "symbol": normalized,
        "exchange": settings.market_exchange,
        "currency": "INR",
        "points": points,
    }


async def fetch_market_quote(symbol: str) -> dict:
    normalized = _norm_symbol(symbol)
    ltp = await groww_client.get_ltp([normalized])
    return {
        "symbol": normalized,
        "exchange": settings.market_exchange,
        "currency": "INR",
        "ltp": float(ltp.get(normalized, 0.0)),
    }

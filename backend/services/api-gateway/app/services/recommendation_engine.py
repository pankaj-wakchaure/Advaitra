from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from app.config import settings
from app.services.groww_client import groww_client


def _rsi(close: pd.Series, period: int = 14) -> float:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return float(50.0 if pd.isna(val) else val)


def _signal_from_score(score: float) -> str:
    if score >= 0.68:
        return "ACCUMULATE"
    if score >= 0.48:
        return "HOLD"
    return "REDUCE"


async def build_live_longterm_recommendations(symbols: list[str]) -> list[dict]:
    tz = ZoneInfo(settings.market_timezone)
    end = datetime.now(tz)
    start = end - timedelta(days=180)
    start_s = start.strftime("%Y-%m-%d %H:%M:%S")
    end_s = end.strftime("%Y-%m-%d %H:%M:%S")

    normalized = [s.strip().upper().replace("NSE:", "").replace("BSE:", "") for s in symbols if s.strip()]
    ltp_map = await groww_client.get_ltp(normalized)
    items: list[dict] = []

    for symbol in normalized:
        candles = await groww_client.get_historical_candles(symbol, start_s, end_s, interval_minutes=1440)
        if not candles:
            continue

        df = pd.DataFrame(candles, columns=["ts", "open", "high", "low", "close", "volume"])
        df["close"] = pd.to_numeric(df["close"], errors="coerce")
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
        df = df.dropna(subset=["close"])
        if len(df) < 30:
            continue

        close = df["close"]
        returns = close.pct_change().dropna()

        momentum_20 = float((close.iloc[-1] / close.iloc[-20]) - 1.0) if len(close) >= 20 else 0.0
        volatility = float(returns.std() * np.sqrt(252)) if not returns.empty else 0.0
        rsi = _rsi(close, 14)
        avg_volume = float(df["volume"].tail(20).mean()) if "volume" in df.columns else 0.0

        ltp = float(ltp_map.get(symbol, close.iloc[-1]))
        price_edge = float((ltp / close.iloc[-1]) - 1.0)

        momentum_score = np.clip((momentum_20 + 0.2) / 0.4, 0, 1)
        vol_score = np.clip(1 - (volatility / 0.6), 0, 1)
        rsi_score = np.clip(1 - abs(rsi - 55) / 45, 0, 1)
        edge_score = np.clip((price_edge + 0.05) / 0.1, 0, 1)

        score = float(0.42 * momentum_score + 0.25 * vol_score + 0.2 * rsi_score + 0.13 * edge_score)

        items.append(
            {
                "symbol": symbol,
                "exchange": settings.market_exchange,
                "currency": "INR",
                "score": round(score, 4),
                "view": _signal_from_score(score),
                "live_price": round(ltp, 2),
                "momentum_20d": round(momentum_20, 4),
                "volatility_annualized": round(volatility, 4),
                "rsi_14": round(rsi, 2),
                "avg_volume_20d": round(avg_volume, 0),
                "data_source": "groww_live_and_historical_nse_cash",
            }
        )

    items.sort(key=lambda x: x["score"], reverse=True)
    return items

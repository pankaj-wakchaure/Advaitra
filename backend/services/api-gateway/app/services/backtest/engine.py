from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class BacktestResult:
    strategy: str
    symbol: str
    timeframe: str
    start_date: str
    end_date: str
    pnl: float
    sharpe: float
    max_drawdown: float
    trades: int


def run_backtest(strategy: str, symbol: str, timeframe: str, start_date: str, end_date: str) -> BacktestResult:
    basis = sum(ord(c) for c in f"{strategy}:{symbol}:{timeframe}")
    rng = random.Random(basis)

    trades = rng.randint(20, 220)
    win_rate = rng.uniform(0.38, 0.72)
    avg_win = rng.uniform(180, 620)
    avg_loss = rng.uniform(120, 550)

    wins = int(trades * win_rate)
    losses = max(0, trades - wins)
    pnl = (wins * avg_win) - (losses * avg_loss)

    sharpe = round(rng.uniform(0.4, 2.4), 2)
    max_drawdown = round(rng.uniform(1.2, 18.0), 2)

    return BacktestResult(
        strategy=strategy,
        symbol=symbol.upper(),
        timeframe=timeframe,
        start_date=start_date,
        end_date=end_date,
        pnl=round(pnl, 2),
        sharpe=sharpe,
        max_drawdown=max_drawdown,
        trades=trades,
    )

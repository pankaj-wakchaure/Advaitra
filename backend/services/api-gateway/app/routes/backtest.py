from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.entities import BacktestRun
from app.schemas.contracts import BacktestRequest
from app.services.backtest.engine import run_backtest

router = APIRouter(tags=["backtest"])


@router.post("/backtest/run")
def run_backtest_route(payload: BacktestRequest, db: Session = Depends(get_db)):
    result = run_backtest(
        strategy=payload.strategy,
        symbol=payload.symbol,
        timeframe=payload.timeframe,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )

    row = BacktestRun(
        strategy=result.strategy,
        symbol=result.symbol,
        timeframe=result.timeframe,
        start_date=result.start_date,
        end_date=result.end_date,
        pnl=result.pnl,
        sharpe=result.sharpe,
        max_drawdown=result.max_drawdown,
        trades=result.trades,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return {
        "run_id": row.id,
        "strategy": row.strategy,
        "symbol": row.symbol,
        "timeframe": row.timeframe,
        "metrics": {
            "pnl": row.pnl,
            "sharpe": row.sharpe,
            "max_drawdown": row.max_drawdown,
            "trades": row.trades,
        },
    }


@router.get("/backtest/runs")
def list_backtest_runs(strategy: str | None = None, db: Session = Depends(get_db)):
    q = db.query(BacktestRun)
    if strategy:
        q = q.filter(BacktestRun.strategy == strategy)
    rows = q.order_by(BacktestRun.created_at.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "strategy": r.strategy,
            "symbol": r.symbol,
            "timeframe": r.timeframe,
            "pnl": r.pnl,
            "sharpe": r.sharpe,
            "max_drawdown": r.max_drawdown,
            "trades": r.trades,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]

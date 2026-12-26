from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.entities import StockScore
from app.schemas.contracts import StockScoreRequest
from app.services.ai.scoring import build_stock_score

router = APIRouter(tags=["ai"])


@router.post("/ai/score")
def score_stock(payload: StockScoreRequest, db: Session = Depends(get_db)):
    out = build_stock_score(payload.symbol, payload.horizon, payload.sentiment_text)

    row = StockScore(
        symbol=out.symbol,
        horizon=out.horizon,
        score=out.score,
        sentiment=out.sentiment,
        momentum=out.momentum,
        valuation=out.valuation,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return {
        "id": row.id,
        "symbol": row.symbol,
        "horizon": row.horizon,
        "score": row.score,
        "components": {
            "sentiment": row.sentiment,
            "momentum": row.momentum,
            "valuation": row.valuation,
        },
        "model_stack": ["finbert-proxy", "pandas-ta-features", "xgboost-ready"],
    }


@router.get("/ai/score/latest")
def latest_scores(symbol: str | None = None, db: Session = Depends(get_db)):
    q = db.query(StockScore)
    if symbol:
        q = q.filter(StockScore.symbol == symbol.upper())
    rows = q.order_by(StockScore.created_at.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "symbol": r.symbol,
            "horizon": r.horizon,
            "score": r.score,
            "sentiment": r.sentiment,
            "momentum": r.momentum,
            "valuation": r.valuation,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]

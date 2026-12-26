from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.entities import Signal
from app.schemas.contracts import SignalGenerateRequest, SignalResponse
from app.services.pubsub import publish_event

router = APIRouter(tags=["signals"])


@router.post("/signals/intraday/generate", response_model=SignalResponse)
def generate_signal(payload: SignalGenerateRequest, db: Session = Depends(get_db)):
    side = "BUY" if hash(payload.symbol) % 2 == 0 else "SELL"
    signal = Signal(
        symbol=payload.symbol.upper(),
        strategy=payload.strategy,
        side=side,
        confidence=0.66,
        reason="Initial deterministic placeholder signal. Replace with AI/TA ensemble.",
    )
    db.add(signal)
    db.commit()
    db.refresh(signal)

    publish_event(
        f"sig.intraday.{signal.strategy}.{signal.symbol}",
        {
            "event_type": "signal.intraday.v1",
            "signal_id": signal.id,
            "symbol": signal.symbol,
            "side": signal.side,
            "confidence": signal.confidence,
        },
    )

    return SignalResponse(
        id=signal.id,
        symbol=signal.symbol,
        strategy=signal.strategy,
        side=signal.side,
        confidence=signal.confidence,
        reason=signal.reason,
    )


@router.get("/signals/intraday/live")
def list_live_signals(db: Session = Depends(get_db)):
    rows = db.query(Signal).order_by(Signal.created_at.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "symbol": r.symbol,
            "strategy": r.strategy,
            "side": r.side,
            "confidence": r.confidence,
            "reason": r.reason,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]

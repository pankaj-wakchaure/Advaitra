from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.config import settings
from app.models.entities import AuditLog, AutoTradingSetting, Order
from app.schemas.contracts import AutoTradingToggleRequest, OrderPlaceRequest
from app.services.task_queue import queue_order_dispatch

router = APIRouter(tags=["trading"])


@router.post("/trading/auto/enable")
def toggle_auto_trading(payload: AutoTradingToggleRequest, db: Session = Depends(get_db)):
    setting = db.query(AutoTradingSetting).filter_by(user_id=payload.user_id).first()
    if not setting:
        setting = AutoTradingSetting(user_id=payload.user_id)
        db.add(setting)

    setting.enabled = payload.enabled
    setting.max_daily_loss = payload.max_daily_loss
    setting.max_position_size = payload.max_position_size

    db.add(
        AuditLog(
            actor=payload.user_id,
            action="AUTO_TRADING_TOGGLE",
            details=f"enabled={payload.enabled}, max_daily_loss={payload.max_daily_loss}",
        )
    )

    db.commit()
    return {"user_id": payload.user_id, "enabled": payload.enabled}


@router.post("/orders/place")
def place_order(payload: OrderPlaceRequest, db: Session = Depends(get_db)):
    if not settings.broker_connections_enabled:
        raise HTTPException(status_code=503, detail="Broker connections are disabled by application configuration.")

    setting = db.query(AutoTradingSetting).filter_by(user_id=payload.user_id).first()
    if not setting or not setting.enabled:
        raise HTTPException(status_code=400, detail="Auto-trading disabled for user")

    order = Order(
        user_id=payload.user_id,
        symbol=payload.symbol.upper(),
        side=payload.side.upper(),
        qty=payload.qty,
        status="QUEUED",
        signal_id=payload.signal_id,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    queue_order_dispatch(order.id)

    db.add(AuditLog(actor=payload.user_id, action="ORDER_QUEUED", details=f"order_id={order.id}"))
    db.commit()

    return {"order_id": order.id, "status": order.status}

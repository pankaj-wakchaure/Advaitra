from fastapi import APIRouter, HTTPException, Query

from app.services.market_data_service import fetch_market_candles, fetch_market_quote

router = APIRouter(tags=["market"])


@router.get("/market/candles")
async def market_candles(symbol: str = Query(..., min_length=1), days: int = Query(90, ge=5, le=365)):
    try:
        return await fetch_market_candles(symbol=symbol, days=days)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Unable to fetch market candles: {exc}") from exc


@router.get("/market/quote")
async def market_quote(symbol: str = Query(..., min_length=1)):
    try:
        return await fetch_market_quote(symbol=symbol)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Unable to fetch market quote: {exc}") from exc

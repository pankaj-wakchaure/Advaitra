from fastapi import APIRouter, HTTPException

from app.config import settings
from app.services.recommendation_engine import build_live_longterm_recommendations

router = APIRouter(tags=["portfolio"])


@router.get("/portfolio/analytics")
def portfolio_analytics(user_id: str):
    # Placeholder read-model response.
    return {
        "user_id": user_id,
        "currency": "INR",
        "invested": 250000.0,
        "current_value": 263500.0,
        "day_pnl": 1800.0,
        "total_pnl": 13500.0,
    }


@router.get("/recommendations/longterm")
async def longterm_recommendations(symbols: str = "RELIANCE,TCS,INFY,HDFCBANK,ICICIBANK"):
    if not settings.broker_connections_enabled:
        raise HTTPException(status_code=503, detail="Broker market-data connections are disabled by application configuration.")

    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not symbol_list:
        raise HTTPException(status_code=400, detail="Provide at least one NSE symbol")

    try:
        items = await build_live_longterm_recommendations(symbol_list)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch Groww India market data: {exc}") from exc

    return {
        "advisory_only": True,
        "disclaimer": "Long-term recommendations are advisory only for Indian equities and never auto-executed.",
        "source": "groww_trade_api",
        "market": {
            "country": settings.market_country,
            "exchange": settings.market_exchange,
            "segment": settings.market_segment,
            "timezone": settings.market_timezone,
            "currency": "INR",
        },
        "symbols": symbol_list,
        "items": items,
    }

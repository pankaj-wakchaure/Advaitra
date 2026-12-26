from pydantic import BaseModel, Field


class SignalGenerateRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    strategy: str = Field(default="momentum_v1", min_length=3, max_length=50)


class SignalResponse(BaseModel):
    id: int
    symbol: str
    strategy: str
    side: str
    confidence: float
    reason: str


class AutoTradingToggleRequest(BaseModel):
    user_id: str
    enabled: bool
    max_daily_loss: float = 5000.0
    max_position_size: float = 100000.0


class OrderPlaceRequest(BaseModel):
    user_id: str
    symbol: str
    side: str
    qty: int = Field(gt=0)
    signal_id: int | None = None


class PortfolioSummary(BaseModel):
    user_id: str
    invested: float
    current_value: float
    day_pnl: float
    total_pnl: float


class StockScoreRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    horizon: str = Field(default="longterm", pattern="^(intraday|swing|longterm)$")
    sentiment_text: str = Field(default="")


class BacktestRequest(BaseModel):
    strategy: str = Field(min_length=3, max_length=80)
    symbol: str = Field(min_length=1, max_length=20)
    timeframe: str = Field(default="1d")
    start_date: str
    end_date: str

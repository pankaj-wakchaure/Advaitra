from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes import ai, ai_research_lab, backtest, chatkit, health, intelligence, market, portfolio, signals, trading
from app.services.ws_bridge import websocket_stream


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/v1")
app.include_router(signals.router, prefix="/v1")
app.include_router(trading.router, prefix="/v1")
app.include_router(portfolio.router, prefix="/v1")
app.include_router(ai.router, prefix="/v1")
app.include_router(backtest.router, prefix="/v1")
app.include_router(market.router, prefix="/v1")
app.include_router(intelligence.router, prefix="/v1")
app.include_router(chatkit.router, prefix="/v1")
app.include_router(ai_research_lab.router, prefix="/v1")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket_stream(websocket)

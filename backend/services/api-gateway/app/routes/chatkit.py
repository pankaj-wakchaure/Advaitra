from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from app.config import settings
from app.services.chatkit_assistant import chatkit_server
from app.services.chatkit_store import ChatContext
from chatkit.server import StreamingResult

router = APIRouter(prefix="/chatkit", tags=["AI research assistant"])
_SESSION_COOKIE = "advaitra_chatkit_session"
_SYMBOL_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9.&_-]{0,19}$")
_DEVELOPMENT_SECRET = "local-development-only-change-this-secret"
_rate_lock = threading.Lock()
_recent_requests: dict[str, deque[float]] = defaultdict(deque)


def _signature(user_id: str) -> str:
    return hmac.new(
        settings.chatkit_session_secret.encode("utf-8"), user_id.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _session_user_id(request: Request) -> str | None:
    token = request.cookies.get(_SESSION_COOKIE, "")
    user_id, separator, provided_signature = token.partition(".")
    if not separator or not user_id or not hmac.compare_digest(_signature(user_id), provided_signature):
        return None
    return user_id


def _ensure_session_secret() -> None:
    if settings.env.casefold() in {"prod", "production"} and settings.chatkit_session_secret == _DEVELOPMENT_SECRET:
        raise HTTPException(status_code=503, detail="Set CHATKIT_SESSION_SECRET before enabling ChatKit in production.")


def _context(request: Request) -> ChatContext:
    user_id = _session_user_id(request)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Chat session missing. Reload the assistant page to create a session.")
    selected_symbol = request.headers.get("x-advaitra-stock-symbol", "").strip().upper()
    if not _SYMBOL_PATTERN.fullmatch(selected_symbol):
        selected_symbol = None
    return ChatContext(user_id=user_id, selected_symbol=selected_symbol)


def _enforce_rate_limit(user_id: str) -> None:
    now = time.monotonic()
    with _rate_lock:
        requests = _recent_requests[user_id]
        while requests and now - requests[0] > 60:
            requests.popleft()
        if len(requests) >= 60:
            raise HTTPException(status_code=429, detail="Chat request limit reached. Wait a minute and retry.")
        requests.append(now)


@router.get("/session")
def create_chat_session(response: Response, request: Request):
    _ensure_session_secret()
    user_id = _session_user_id(request) or secrets.token_urlsafe(24)
    response.set_cookie(
        key=_SESSION_COOKIE,
        value=f"{user_id}.{_signature(user_id)}",
        httponly=True,
        secure=settings.env.casefold() in {"prod", "production"},
        samesite="lax",
        max_age=60 * 60 * 24 * 90,
        path="/v1/chatkit",
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        "status": "ready" if bool(settings.openai_api_key) else "needs_api_key",
        "model": settings.openai_model,
        "identity": "anonymous browser session",
    }


@router.get("/status")
def chatkit_status():
    return {
        "configured": bool(settings.openai_api_key),
        "model": settings.openai_model,
        "identity": "anonymous browser session",
        "sources": {
            "public_news_and_exchange_feeds": True,
            "groww_market_data": settings.broker_connections_enabled and bool(settings.groww_access_token or (settings.groww_api_key and settings.groww_api_secret)),
            "financial_statement_provider": False,
        },
    }


@router.post("")
async def chatkit_endpoint(request: Request):
    _ensure_session_secret()
    context = _context(request)
    _enforce_rate_limit(context.user_id)
    body = await request.body()
    if len(body) > 1_000_000:
        raise HTTPException(status_code=413, detail="Chat request is too large.")
    result = await chatkit_server.process(body, context)
    if isinstance(result, StreamingResult):
        return StreamingResponse(
            result,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return Response(content=result.json, media_type="application/json")

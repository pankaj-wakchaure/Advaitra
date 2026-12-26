from fastapi import WebSocket
from redis.asyncio import Redis

from app.config import settings


async def websocket_stream(websocket: WebSocket):
    await websocket.accept()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    pubsub = redis.pubsub()
    await pubsub.psubscribe("sig.intraday.*", "exec.orders.status.*")

    try:
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=10)
            if not msg:
                await websocket.send_json({"event_type": "system.heartbeat.v1"})
                continue

            data = msg.get("data")
            if isinstance(data, str):
                await websocket.send_text(data)
    finally:
        await pubsub.close()
        await redis.close()

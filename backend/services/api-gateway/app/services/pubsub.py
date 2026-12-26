import json
from redis import Redis

from app.config import settings


def get_redis() -> Redis:
    return Redis.from_url(settings.redis_url, decode_responses=True)


def publish_event(channel: str, payload: dict) -> None:
    client = get_redis()
    client.publish(channel, json.dumps(payload))

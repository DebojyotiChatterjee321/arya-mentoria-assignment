"""Tiny async cache wrapper. Falls back to a no-op when REDIS_URL is unset."""
import hashlib
import json
from typing import Any

from redis import asyncio as aioredis

from ..config import get_settings

_redis: aioredis.Redis | None = None
_attempted = False


async def _connect() -> aioredis.Redis | None:
    global _redis, _attempted
    if _redis is not None or _attempted:
        return _redis

    _attempted = True
    settings = get_settings()
    if not settings.redis_url:
        return None

    try:
        client = aioredis.from_url(settings.redis_url, decode_responses=True)
        await client.ping()
        _redis = client
    except Exception:
        # Cache is non-critical; if Redis is unavailable we just go without it.
        _redis = None
    return _redis


def reasoning_key(profile_signature: str, job_id: str, model: str) -> str:
    raw = f"{profile_signature}|{job_id}|{model}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:24]
    return f"arya:reasoning:{digest}"


async def get(key: str) -> Any | None:
    client = await _connect()
    if client is None:
        return None
    raw = await client.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


async def set(key: str, value: Any, ttl: int | None = None) -> None:
    client = await _connect()
    if client is None:
        return
    payload = json.dumps(value)
    if ttl is None:
        ttl = get_settings().cache_ttl_seconds
    await client.set(key, payload, ex=ttl)

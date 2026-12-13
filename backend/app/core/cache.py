"""In-process TTL caches for hot read paths."""
from __future__ import annotations

import asyncio
from typing import Any

from cachetools import TTLCache

from app.core.config import get_settings

_settings = get_settings()

# Separate caches so TTLs can differ
_gallery_cache: TTLCache = TTLCache(maxsize=32, ttl=_settings.gallery_cache_ttl)
_identity_cache: TTLCache = TTLCache(maxsize=512, ttl=_settings.identity_cache_ttl)
_lock = asyncio.Lock()


async def get_cached(cache: TTLCache, key: Any):
    async with _lock:
        return cache.get(key)


async def set_cached(cache: TTLCache, key: Any, value: Any) -> None:
    async with _lock:
        cache[key] = value


async def invalidate(cache: TTLCache, key: Any) -> None:
    async with _lock:
        cache.pop(key, None)


def gallery_cache() -> TTLCache:
    return _gallery_cache


def identity_cache() -> TTLCache:
    return _identity_cache


def clear_all() -> None:
    """Used in tests to reset state between runs."""
    _gallery_cache.clear()
    _identity_cache.clear()

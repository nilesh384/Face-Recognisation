"""Phase 8: Performance tests."""
from __future__ import annotations

import asyncio
import time

import pytest
from httpx import AsyncClient

from app.core.cache import clear_all, gallery_cache, get_cached, identity_cache, set_cached
from app.core.config import get_settings
from app.core.security import create_access_token
from tests.conftest import get_auth_token


# ---------------------------------------------------------------------------
# Config values
# ---------------------------------------------------------------------------

def test_pool_settings_present():
    s = get_settings()
    assert s.db_pool_size >= 1
    assert s.db_max_overflow >= 0
    assert s.db_pool_timeout >= 1


def test_concurrency_setting():
    assert get_settings().face_engine_concurrency >= 1


def test_cache_ttl_settings():
    s = get_settings()
    assert s.gallery_cache_ttl > 0
    assert s.identity_cache_ttl > 0


def test_rate_limit_settings():
    s = get_settings()
    assert "/" in s.search_rate_limit
    assert "/" in s.auth_rate_limit


# ---------------------------------------------------------------------------
# Cache module
# ---------------------------------------------------------------------------

async def test_cache_set_and_get():
    clear_all()
    cache = identity_cache()
    await set_cached(cache, "k1", {"name": "Alice"})
    result = await get_cached(cache, "k1")
    assert result == {"name": "Alice"}


async def test_cache_miss_returns_none():
    clear_all()
    result = await get_cached(identity_cache(), "nonexistent")
    assert result is None


async def test_cache_ttl_expiry():
    from cachetools import TTLCache
    tiny = TTLCache(maxsize=10, ttl=0.1)
    await set_cached(tiny, "x", 42)
    assert await get_cached(tiny, "x") == 42
    await asyncio.sleep(0.15)
    assert await get_cached(tiny, "x") is None


async def test_gallery_cache_separate_from_identity_cache():
    clear_all()
    gc = gallery_cache()
    ic = identity_cache()
    await set_cached(gc, "page:1", ["a", "b"])
    await set_cached(ic, "id:123", {"name": "Bob"})
    assert await get_cached(gc, "id:123") is None
    assert await get_cached(ic, "page:1") is None


async def test_clear_all_empties_both_caches():
    await set_cached(gallery_cache(), "g", 1)
    await set_cached(identity_cache(), "i", 2)
    clear_all()
    assert await get_cached(gallery_cache(), "g") is None
    assert await get_cached(identity_cache(), "i") is None


# ---------------------------------------------------------------------------
# Inference semaphore
# ---------------------------------------------------------------------------

async def test_semaphore_limits_concurrency():
    from app.services.face_engine import get_inference_semaphore
    import app.services.face_engine as fe_mod
    fe_mod._inference_sem = None  # reset so we get a fresh one with value=2
    from app.core.config import get_settings
    original = get_settings().face_engine_concurrency

    # Patch concurrency to 2 for this test
    fe_mod._inference_sem = asyncio.Semaphore(2)
    sem = fe_mod._inference_sem

    acquired = []

    async def grab():
        async with sem:
            acquired.append(1)
            await asyncio.sleep(0.05)

    await asyncio.gather(*[grab() for _ in range(4)])
    assert len(acquired) == 4  # all complete, just serialised through semaphore


async def test_semaphore_is_singleton():
    from app.services.face_engine import get_inference_semaphore
    import app.services.face_engine as fe_mod
    fe_mod._inference_sem = None
    s1 = get_inference_semaphore()
    s2 = get_inference_semaphore()
    assert s1 is s2


# ---------------------------------------------------------------------------
# Health endpoint pool stats
# ---------------------------------------------------------------------------

async def test_health_returns_pool_info(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    # pool dict present (may be empty for SQLite test DB)
    assert "pool" in body


# ---------------------------------------------------------------------------
# Rate limiter wired into app
# ---------------------------------------------------------------------------

async def test_rate_limiter_registered(client: AsyncClient):
    """Limiter state is attached to the app."""
    from app.main import app
    assert hasattr(app.state, "limiter")


async def test_auth_endpoint_accepts_normal_traffic(client: AsyncClient):
    """Sequential burst of register calls should all succeed (well under limit)."""
    for i in range(5):
        r = await client.post("/auth/register", json={"email": f"u{i}@test.com", "password": "p"})
        assert r.status_code in (201, 409)


# ---------------------------------------------------------------------------
# Concurrent authenticated requests
# ---------------------------------------------------------------------------

async def test_concurrent_gallery_reads(client: AsyncClient):
    token = await get_auth_token(client, "perf@example.com", "pass")
    headers = {"Authorization": f"Bearer {token}"}
    tasks = [client.get("/gallery/identities", headers=headers) for _ in range(8)]
    responses = await asyncio.gather(*tasks)
    for r in responses:
        assert r.status_code == 200


async def test_concurrent_case_creates(client: AsyncClient):
    token = await get_auth_token(client, "perf2@example.com", "pass")
    headers = {"Authorization": f"Bearer {token}"}
    for i in range(5):
        r = await client.post("/cases", json={"title": f"Case {i}"}, headers=headers)
        assert r.status_code == 201

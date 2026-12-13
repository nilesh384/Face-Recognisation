"""Security hardening tests."""
from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.conftest import get_auth_token


# ---------------------------------------------------------------------------
# Secret key validator
# ---------------------------------------------------------------------------

def test_secret_key_rejects_default():
    from pydantic import ValidationError
    from app.core.config import Settings
    import pytest
    with pytest.raises((ValidationError, ValueError)):
        Settings(secret_key="change-me", database_url="sqlite+aiosqlite:///:memory:")


def test_secret_key_rejects_short():
    from pydantic import ValidationError
    from app.core.config import Settings
    with pytest.raises((ValidationError, ValueError)):
        Settings(secret_key="tooshort", database_url="sqlite+aiosqlite:///:memory:")


def test_secret_key_accepts_valid():
    from app.core.config import Settings
    s = Settings(secret_key="a" * 32, database_url="sqlite+aiosqlite:///:memory:")
    assert s.secret_key == "a" * 32


# ---------------------------------------------------------------------------
# Token revocation (logout)
# ---------------------------------------------------------------------------

async def test_logout_invalidates_token(client: AsyncClient):
    token = await get_auth_token(client, "logout@example.com", "pass")
    headers = {"Authorization": f"Bearer {token}"}

    # Token works before logout
    resp = await client.get("/auth/me", headers=headers)
    assert resp.status_code == 200

    # Logout
    resp = await client.post("/auth/logout", headers=headers)
    assert resp.status_code == 204

    # Token no longer works
    resp = await client.get("/auth/me", headers=headers)
    assert resp.status_code == 401


async def test_logout_without_token_returns_401(client: AsyncClient):
    resp = await client.post("/auth/logout")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Admin role enforcement
# ---------------------------------------------------------------------------

async def test_non_admin_cannot_self_assign_admin(client: AsyncClient):
    resp = await client.post(
        "/auth/register",
        json={"email": "attacker@example.com", "password": "p", "role": "admin"},
    )
    assert resp.status_code == 403


async def test_detect_requires_admin(client: AsyncClient):
    # Investigator token should get 403
    token = await get_auth_token(client, "inv@example.com", "pass")
    import io
    from PIL import Image as PILImage
    buf = io.BytesIO()
    PILImage.new("RGB", (100, 100), color=(128, 128, 128)).save(buf, format="JPEG")
    buf.seek(0)
    resp = await client.post(
        "/detect",
        files={"file": ("test.jpg", buf, "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


async def test_detect_requires_auth(client: AsyncClient):
    import io
    from PIL import Image as PILImage
    buf = io.BytesIO()
    PILImage.new("RGB", (100, 100)).save(buf, format="JPEG")
    buf.seek(0)
    resp = await client.post("/detect", files={"file": ("test.jpg", buf, "image/jpeg")})
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Revocation cleans up expired tokens
# ---------------------------------------------------------------------------

def test_revoke_token_prunes_expired():
    from app.services.auth import _revoked, revoke_token
    from app.core.security import create_access_token
    from datetime import datetime, timezone, timedelta

    _revoked.clear()
    # Create a token that's already expired (negative expiry won't work with jose,
    # so we manually insert a stale entry)
    _revoked["stale_token"] = datetime(2000, 1, 1, tzinfo=timezone.utc)

    # Revoking a new valid token should prune the stale one
    token = create_access_token("test-user-id", "investigator")
    revoke_token(token)

    assert "stale_token" not in _revoked
    _revoked.clear()

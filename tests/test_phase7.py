"""Phase 7: Auth + Security tests."""
from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.conftest import get_auth_token


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------

async def test_register_success(client: AsyncClient):
    resp = await client.post("/auth/register", json={"email": "alice@example.com", "password": "secret123"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "alice@example.com"
    assert body["role"] == "investigator"
    assert body["is_active"] is True
    assert "id" in body


async def test_register_duplicate_email(client: AsyncClient):
    payload = {"email": "bob@example.com", "password": "pass"}
    await client.post("/auth/register", json=payload)
    resp = await client.post("/auth/register", json=payload)
    assert resp.status_code == 409


async def test_register_invalid_role(client: AsyncClient):
    resp = await client.post("/auth/register", json={"email": "x@x.com", "password": "p", "role": "superuser"})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Login / token
# ---------------------------------------------------------------------------

async def test_login_success(client: AsyncClient):
    await client.post("/auth/register", json={"email": "carol@example.com", "password": "mypassword"})
    resp = await client.post("/auth/token", data={"username": "carol@example.com", "password": "mypassword"})
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


async def test_login_wrong_password(client: AsyncClient):
    await client.post("/auth/register", json={"email": "dave@example.com", "password": "correct"})
    resp = await client.post("/auth/token", data={"username": "dave@example.com", "password": "wrong"})
    assert resp.status_code == 401


async def test_login_unknown_user(client: AsyncClient):
    resp = await client.post("/auth/token", data={"username": "nobody@example.com", "password": "x"})
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# /auth/me
# ---------------------------------------------------------------------------

async def test_me_authenticated(client: AsyncClient):
    token = await get_auth_token(client, "eve@example.com", "pass123")
    resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["email"] == "eve@example.com"


async def test_me_no_token(client: AsyncClient):
    resp = await client.get("/auth/me")
    assert resp.status_code == 401


async def test_me_invalid_token(client: AsyncClient):
    resp = await client.get("/auth/me", headers={"Authorization": "Bearer notavalidtoken"})
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Protected endpoints require auth
# ---------------------------------------------------------------------------

async def test_gallery_requires_auth(client: AsyncClient):
    resp = await client.get("/gallery/identities")
    assert resp.status_code == 401


async def test_search_requires_auth(client: AsyncClient):
    resp = await client.post("/search", data={})
    assert resp.status_code == 401


async def test_cases_requires_auth(client: AsyncClient):
    resp = await client.get("/cases")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Authenticated access works
# ---------------------------------------------------------------------------

async def test_gallery_accessible_with_token(client: AsyncClient):
    token = await get_auth_token(client, "frank@example.com", "pass")
    resp = await client.get("/gallery/identities", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


async def test_cases_accessible_with_token(client: AsyncClient):
    token = await get_auth_token(client, "grace@example.com", "pass")
    resp = await client.get("/cases", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


async def test_create_case_with_token(client: AsyncClient):
    token = await get_auth_token(client, "henry@example.com", "pass")
    resp = await client.post(
        "/cases",
        json={"title": "Test Case", "description": "Phase 7 test"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    assert resp.json()["title"] == "Test Case"


# ---------------------------------------------------------------------------
# Admin role
# ---------------------------------------------------------------------------

async def test_admin_register_and_login(client: AsyncClient):
    resp = await client.post("/auth/register", json={"email": "admin@example.com", "password": "adminpass", "role": "admin"})
    assert resp.status_code == 201
    assert resp.json()["role"] == "admin"

    token_resp = await client.post("/auth/token", data={"username": "admin@example.com", "password": "adminpass"})
    assert token_resp.status_code == 200

    me_resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {token_resp.json()['access_token']}"})
    assert me_resp.json()["role"] == "admin"

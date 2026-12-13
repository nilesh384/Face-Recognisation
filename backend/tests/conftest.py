"""Shared pytest fixtures."""
from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import Base
from app.db.session import get_db
from app.main import app

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Clear slowapi in-memory storage between tests to avoid cross-test 429s."""
    from app.core.limiter import limiter
    limiter._storage.reset()
    yield


@pytest_asyncio.fixture
async def db_session():
    """In-memory SQLite session for unit tests that don't need pgvector."""
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession):
    """Test client with DB override."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def get_auth_token(client: AsyncClient, email: str = "test@example.com", password: str = "testpass123") -> str:
    """Register a user and return a Bearer token."""
    await client.post("/auth/register", json={"email": email, "password": password})
    resp = await client.post("/auth/token", data={"username": email, "password": password})
    return resp.json()["access_token"]

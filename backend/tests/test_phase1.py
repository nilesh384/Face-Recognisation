"""Tests for Phase 1: foundation."""
from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_ok(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["db"] == "ok"
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_health_response_shape(client: AsyncClient) -> None:
    response = await client.get("/health")
    data = response.json()
    assert {"status", "db", "timestamp"}.issubset(data.keys())


def test_settings_import() -> None:
    from app.core.config import get_settings

    s = get_settings()
    assert isinstance(s.default_top_k, int)
    assert s.default_top_k > 0
    assert 0.0 < s.default_search_threshold < 1.0


def test_models_import() -> None:
    from app.db.models import (
        AuditLog,
        Case,
        CaseNote,
        FaceEmbedding,
        Identity,
        Image,
        Search,
        SearchResult,
        User,
    )

    # Verify table names
    assert User.__tablename__ == "users"
    assert Identity.__tablename__ == "identities"
    assert FaceEmbedding.__tablename__ == "face_embeddings"
    assert Image.__tablename__ == "images"
    assert Case.__tablename__ == "cases"
    assert CaseNote.__tablename__ == "case_notes"
    assert Search.__tablename__ == "searches"
    assert SearchResult.__tablename__ == "search_results"
    assert AuditLog.__tablename__ == "audit_logs"


def test_cors_origins_list() -> None:
    from app.core.config import get_settings

    s = get_settings()
    origins = s.cors_origins_list
    assert isinstance(origins, list)
    assert len(origins) >= 1

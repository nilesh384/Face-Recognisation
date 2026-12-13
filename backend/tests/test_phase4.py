"""Phase 4 tests: search service logic (no DB required)."""
from __future__ import annotations

import uuid
import unittest.mock as mock

import numpy as np
import pytest

from app.services.search import RawMatch, confidence_band, vector_search


# ---------------------------------------------------------------------------
# Confidence band
# ---------------------------------------------------------------------------

def test_confidence_high() -> None:
    assert confidence_band(0.65) == "high"
    assert confidence_band(0.90) == "high"


def test_confidence_medium() -> None:
    assert confidence_band(0.45) == "medium"
    assert confidence_band(0.64) == "medium"


def test_confidence_low() -> None:
    assert confidence_band(0.0) == "low"
    assert confidence_band(0.44) == "low"


# ---------------------------------------------------------------------------
# vector_search grouping logic (mocked DB)
# ---------------------------------------------------------------------------

def _make_row(
    identity_id: uuid.UUID,
    name: str,
    score: float,
    image_path: str | None = None,
    image_id: uuid.UUID | None = None,
):
    row = mock.MagicMock()
    row.identity_id = identity_id
    row.name = name
    row.source = "LFW"
    row.consent_status = "dataset_license"
    row.score = score
    row.image_path = image_path
    row.image_id = image_id
    return row


@pytest.mark.asyncio
async def test_vector_search_groups_by_identity() -> None:
    """Multiple embeddings for same identity → only best score returned."""
    iid = uuid.uuid4()
    image_id = uuid.uuid4()
    rows = [
        _make_row(iid, "Alice", 0.80, image_id=image_id),
        _make_row(iid, "Alice", 0.70),  # same identity, lower score
        _make_row(uuid.uuid4(), "Bob", 0.60),
    ]

    db = mock.AsyncMock()
    result_mock = mock.MagicMock()
    result_mock.fetchall.return_value = rows
    db.execute = mock.AsyncMock(return_value=result_mock)

    embedding = np.random.randn(512).astype(np.float32)
    embedding /= np.linalg.norm(embedding)

    matches = await vector_search(db, embedding, top_k=10, threshold=0.45)

    assert len(matches) == 2
    alice = next(m for m in matches if m.name == "Alice")
    assert alice.score == pytest.approx(0.80)  # best score kept
    assert alice.image_id == image_id


@pytest.mark.asyncio
async def test_vector_search_respects_top_k() -> None:
    rows = [_make_row(uuid.uuid4(), f"Person{i}", 0.9 - i * 0.05) for i in range(20)]

    db = mock.AsyncMock()
    result_mock = mock.MagicMock()
    result_mock.fetchall.return_value = rows
    db.execute = mock.AsyncMock(return_value=result_mock)

    embedding = np.random.randn(512).astype(np.float32)
    embedding /= np.linalg.norm(embedding)

    matches = await vector_search(db, embedding, top_k=5, threshold=0.0)
    assert len(matches) == 5


@pytest.mark.asyncio
async def test_vector_search_empty_returns_no_match() -> None:
    db = mock.AsyncMock()
    result_mock = mock.MagicMock()
    result_mock.fetchall.return_value = []
    db.execute = mock.AsyncMock(return_value=result_mock)

    embedding = np.random.randn(512).astype(np.float32)
    embedding /= np.linalg.norm(embedding)

    matches = await vector_search(db, embedding, top_k=10, threshold=0.45)
    assert matches == []


@pytest.mark.asyncio
async def test_vector_search_sorted_by_score_desc() -> None:
    rows = [
        _make_row(uuid.uuid4(), "Low", 0.50),
        _make_row(uuid.uuid4(), "High", 0.85),
        _make_row(uuid.uuid4(), "Mid", 0.65),
    ]

    db = mock.AsyncMock()
    result_mock = mock.MagicMock()
    result_mock.fetchall.return_value = rows
    db.execute = mock.AsyncMock(return_value=result_mock)

    embedding = np.random.randn(512).astype(np.float32)
    embedding /= np.linalg.norm(embedding)

    matches = await vector_search(db, embedding, top_k=10, threshold=0.0)
    scores = [m.score for m in matches]
    assert scores == sorted(scores, reverse=True)


# ---------------------------------------------------------------------------
# save_search
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_save_search_persists_results() -> None:
    from app.services.search import save_search
    from app.db.models import Search

    db = mock.AsyncMock()
    db.flush = mock.AsyncMock()
    db.commit = mock.AsyncMock()
    db.refresh = mock.AsyncMock()

    fake_search = mock.MagicMock(spec=Search)
    fake_search.id = uuid.uuid4()
    fake_search.created_at = __import__("datetime").datetime.now()

    added = []
    def capture_add(obj):
        added.append(obj)
        if isinstance(obj, Search):
            obj.id = fake_search.id
            obj.created_at = fake_search.created_at

    db.add = mock.MagicMock(side_effect=capture_add)

    matches = [
        RawMatch(uuid.uuid4(), "Alice", "LFW", "dataset_license", 0.82, None),
        RawMatch(uuid.uuid4(), "Bob", "LFW", "dataset_license", 0.61, None),
    ]
    embedding = np.random.randn(512).astype(np.float32)

    search = await save_search(
        db,
        user_id=uuid.uuid4(),
        embedding=embedding,
        matches=matches,
        top_k=10,
        threshold=0.45,
        face_index=0,
    )

    # 1 Search + 2 SearchResult objects added
    assert len(added) == 3
    db.commit.assert_called_once()

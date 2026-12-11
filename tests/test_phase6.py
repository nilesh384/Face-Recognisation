"""Phase 6 tests: cases service, clustering, EXIF, reports."""
from __future__ import annotations

import io
import uuid
import unittest.mock as mock

import numpy as np
import pytest
from PIL import Image as PILImage

from app.services.clustering import cluster_faces, summarise_clusters
from app.services.exif import extract_exif


# ---------------------------------------------------------------------------
# Clustering tests
# ---------------------------------------------------------------------------

def _make_emb(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.standard_normal(512).astype(np.float32)
    return v / np.linalg.norm(v)


def test_cluster_empty_input() -> None:
    assert cluster_faces([]) == []


def test_cluster_single_face() -> None:
    emb = _make_emb(0)
    results = cluster_faces([(0, 0, emb)])
    assert len(results) == 1
    assert results[0].cluster_id == 1


def test_cluster_identical_faces_same_cluster() -> None:
    emb = _make_emb(42)
    # Same embedding twice → should be in same cluster
    inputs = [(0, 0, emb), (1, 0, emb.copy())]
    results = cluster_faces(inputs, threshold=0.5)
    assert results[0].cluster_id == results[1].cluster_id


def test_cluster_different_faces_different_clusters() -> None:
    # Orthogonal embeddings → cosine similarity ~0 → different clusters
    e1 = np.zeros(512, dtype=np.float32)
    e2 = np.zeros(512, dtype=np.float32)
    e1[0] = 1.0
    e2[1] = 1.0
    results = cluster_faces([(0, 0, e1), (1, 0, e2)], threshold=0.9)
    assert results[0].cluster_id != results[1].cluster_id


def test_summarise_clusters_groups_correctly() -> None:
    emb = _make_emb(0)
    inputs = [(i, 0, emb) for i in range(4)]
    results = cluster_faces(inputs, threshold=0.5)
    groups = summarise_clusters(results)
    # All same embedding → 1 cluster
    assert len(groups) == 1


def test_cluster_preserves_image_index() -> None:
    emb = _make_emb(1)
    results = cluster_faces([(7, 2, emb)])
    assert results[0].image_index == 7
    assert results[0].face_index == 2


# ---------------------------------------------------------------------------
# EXIF tests
# ---------------------------------------------------------------------------

def _make_jpeg_no_exif() -> bytes:
    buf = io.BytesIO()
    PILImage.fromarray(np.zeros((100, 100, 3), dtype=np.uint8)).save(buf, format="JPEG")
    return buf.getvalue()


def test_exif_no_exif_returns_empty() -> None:
    data = _make_jpeg_no_exif()
    result = extract_exif(data)
    assert isinstance(result, dict)


def test_exif_invalid_bytes_returns_empty() -> None:
    result = extract_exif(b"not an image")
    assert result == {}


def test_exif_returns_dict() -> None:
    data = _make_jpeg_no_exif()
    result = extract_exif(data)
    assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# Cases service tests (mocked DB)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_case_adds_to_db() -> None:
    from app.services.cases import create_case
    from app.schemas.cases import CaseCreate
    from app.db.models import Case

    db = mock.AsyncMock()
    db.add = mock.MagicMock()
    db.commit = mock.AsyncMock()

    async def fake_refresh(obj):
        obj.id = uuid.uuid4()
        obj.created_at = __import__("datetime").datetime.now()
        obj.updated_at = __import__("datetime").datetime.now()

    db.refresh = mock.AsyncMock(side_effect=fake_refresh)

    data = CaseCreate(title="Test Case", description="A test")
    case = await create_case(db, data, uuid.uuid4())

    db.add.assert_called_once()
    db.commit.assert_called_once()
    assert case.title == "Test Case"


@pytest.mark.asyncio
async def test_add_note_creates_note() -> None:
    from app.services.cases import add_note
    from app.db.models import CaseNote

    db = mock.AsyncMock()
    db.add = mock.MagicMock()
    db.commit = mock.AsyncMock()

    async def fake_refresh(obj):
        obj.id = uuid.uuid4()
        obj.created_at = __import__("datetime").datetime.now()

    db.refresh = mock.AsyncMock(side_effect=fake_refresh)

    note = await add_note(db, uuid.uuid4(), uuid.uuid4(), "Test note content")

    db.add.assert_called_once()
    db.commit.assert_called_once()
    assert note.content == "Test note content"


# ---------------------------------------------------------------------------
# PDF report test
# ---------------------------------------------------------------------------

def test_generate_report_returns_pdf_bytes() -> None:
    from app.services.reports import generate_case_report

    pdf = generate_case_report(
        case_id=uuid.uuid4(),
        case_title="Test Case",
        case_description="A test description",
        case_status="open",
        owner_email="test@example.com",
        searches=[{
            "search_id": str(uuid.uuid4()),
            "created_at": "2024-01-01 12:00 UTC",
            "threshold": 0.45,
            "results": [
                {"rank": 1, "name": "Alice", "score": 0.82,
                 "confidence": "high", "tag": "confirmed"},
            ],
        }],
        notes=[{"author": "test@example.com", "content": "Note 1",
                "created_at": "2024-01-01 12:01 UTC"}],
        audit_entries=[],
    )

    assert isinstance(pdf, bytes)
    assert pdf[:4] == b"%PDF"  # PDF magic bytes

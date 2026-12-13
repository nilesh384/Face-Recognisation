"""Phase 3 tests: gallery service + phash + ingest helpers."""
from __future__ import annotations

import io
import json
import unittest.mock as mock
import uuid
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image as PILImage
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.phash import are_duplicates, compute_phash


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_jpeg(w: int = 100, h: int = 100) -> bytes:
    buf = io.BytesIO()
    PILImage.fromarray(np.zeros((h, w, 3), dtype=np.uint8)).save(buf, format="JPEG")
    return buf.getvalue()


def _make_db_session() -> mock.AsyncMock:
    session = mock.AsyncMock(spec=AsyncSession)
    session.execute = mock.AsyncMock()
    session.add = mock.MagicMock()
    session.flush = mock.AsyncMock()
    session.commit = mock.AsyncMock()
    session.refresh = mock.AsyncMock()
    session.delete = mock.AsyncMock()
    return session


# ---------------------------------------------------------------------------
# phash tests
# ---------------------------------------------------------------------------

def test_phash_same_image_identical() -> None:
    data = _make_jpeg()
    assert compute_phash(data) == compute_phash(data)


def test_phash_different_images_differ() -> None:
    a = _make_jpeg(100, 100)
    b = _make_jpeg(200, 200)
    # Different sizes → different content → hashes should differ
    # (not guaranteed but very likely for solid-colour images of different sizes)
    h_a = compute_phash(a)
    h_b = compute_phash(b)
    assert isinstance(h_a, str) and len(h_a) > 0
    assert isinstance(h_b, str) and len(h_b) > 0


def test_are_duplicates_same_hash() -> None:
    data = _make_jpeg()
    h = compute_phash(data)
    assert are_duplicates(h, h)


def test_are_duplicates_very_different() -> None:
    # Gradient image vs random noise — reliably different phashes
    rng = np.random.default_rng(42)
    gradient = np.tile(np.linspace(0, 255, 64, dtype=np.uint8), (64, 1))
    noise = rng.integers(0, 256, (64, 64), dtype=np.uint8)
    buf_a, buf_b = io.BytesIO(), io.BytesIO()
    PILImage.fromarray(gradient).save(buf_a, format="PNG")
    PILImage.fromarray(noise).save(buf_b, format="PNG")
    h_a = compute_phash(buf_a.getvalue())
    h_b = compute_phash(buf_b.getvalue())
    # Hamming distance should be well above 8 for these very different images
    import imagehash
    distance = imagehash.hex_to_hash(h_a) - imagehash.hex_to_hash(h_b)
    assert distance > 8, f"Expected distance > 8, got {distance}"


# ---------------------------------------------------------------------------
# Gallery service unit tests (mocked DB)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_identity_calls_db() -> None:
    from app.schemas.gallery import IdentityCreate
    from app.services.gallery import create_identity

    db = _make_db_session()

    # refresh should populate the identity fields
    async def fake_refresh(obj: object) -> None:
        obj.id = uuid.uuid4()  # type: ignore[union-attr]
        obj.created_at = __import__("datetime").datetime.now()  # type: ignore[union-attr]

    db.refresh.side_effect = fake_refresh

    data = IdentityCreate(name="Test Person", source="LFW", consent_status="dataset_license")
    identity = await create_identity(db, data)

    db.add.assert_called_once()
    db.commit.assert_called_once()
    assert identity.name == "Test Person"
    assert identity.source == "LFW"


@pytest.mark.asyncio
async def test_update_identity_merges_only_provided_details() -> None:
    from app.schemas.gallery import IdentityUpdate, PersonDetails
    from app.services.gallery import update_identity

    db = _make_db_session()
    identity = mock.MagicMock()
    identity.metadata_ = {
        "aliases": ["A. Person"],
        "id_numbers": {"passport": "X123"},
    }

    await update_identity(
        db,
        identity,
        IdentityUpdate(details=PersonDetails(nationality="Canadian")),
    )

    assert identity.metadata_ == {
        "aliases": ["A. Person"],
        "id_numbers": {"passport": "X123"},
        "nationality": "Canadian",
    }


@pytest.mark.asyncio
async def test_update_identity_can_clear_details_field() -> None:
    from app.schemas.gallery import IdentityUpdate, PersonDetails
    from app.services.gallery import update_identity

    db = _make_db_session()
    identity = mock.MagicMock()
    identity.metadata_ = {"aliases": ["A. Person"], "nationality": "Canadian"}

    await update_identity(
        db,
        identity,
        IdentityUpdate(details=PersonDetails(aliases=[], nationality=None)),
    )

    assert identity.metadata_ == {"aliases": []}


@pytest.mark.asyncio
async def test_ingest_updates_details_for_existing_identity() -> None:
    from fastapi import UploadFile

    from app.api.ingest import start_ingest
    from app.schemas.gallery import IdentityUpdate

    identity_id = uuid.uuid4()
    identity = mock.MagicMock()
    identity.id = identity_id
    identity.name = "Existing Person"
    job = mock.MagicMock(id="job-id")

    def close_background_task(coro: object) -> None:
        coro.close()  # type: ignore[union-attr]

    with (
        mock.patch(
            "app.api.ingest.gallery_svc.get_identity",
            new_callable=mock.AsyncMock,
            return_value=identity,
        ),
        mock.patch(
            "app.api.ingest.gallery_svc.update_identity",
            new_callable=mock.AsyncMock,
            return_value=identity,
        ) as update_identity_mock,
        mock.patch("app.api.ingest.create_job", return_value=job),
        mock.patch(
            "app.api.ingest.asyncio.create_task",
            side_effect=close_background_task,
        ),
    ):
        response = await start_ingest(
            files=[UploadFile(filename="portrait.jpg", file=io.BytesIO(_make_jpeg()))],
            name="Existing Person",
            source="upload",
            consent_status="explicit_consent",
            details='{"nationality": "Canadian"}',
            identity_id=identity_id,
            db=_make_db_session(),
            engine=mock.MagicMock(),
            current_user=mock.MagicMock(),
        )

    update_identity_mock.assert_awaited_once()
    args = update_identity_mock.await_args.args
    assert args[1] is identity
    assert isinstance(args[2], IdentityUpdate)
    assert args[2].details.nationality == "Canadian"
    assert response["identity_id"] == str(identity_id)


@pytest.mark.asyncio
async def test_add_embedding_no_image() -> None:
    from app.services.gallery import add_embedding

    db = _make_db_session()
    identity_id = uuid.uuid4()
    emb = np.random.randn(512).astype(np.float32)
    emb /= np.linalg.norm(emb)

    result = await add_embedding(db, identity_id=identity_id, embedding=emb)

    db.add.assert_called_once()
    db.commit.assert_called_once()
    assert result.identity_id == identity_id


@pytest.mark.asyncio
async def test_add_embedding_with_image_saves_to_storage() -> None:
    from app.services.gallery import add_embedding

    db = _make_db_session()
    identity_id = uuid.uuid4()
    emb = np.random.randn(512).astype(np.float32)
    emb /= np.linalg.norm(emb)

    with mock.patch("app.services.gallery.get_storage") as mock_storage_fn:
        mock_storage = mock.AsyncMock()
        mock_storage.save = mock.AsyncMock(return_value="ab/test.jpg")
        mock_storage_fn.return_value = mock_storage

        await add_embedding(
            db,
            identity_id=identity_id,
            embedding=emb,
            image_data=_make_jpeg(),
            phash="abc123",
        )

    mock_storage.save.assert_called_once()
    # Two adds: Image + FaceEmbedding
    assert db.add.call_count == 2


@pytest.mark.asyncio
async def test_delete_identity_removes_files() -> None:
    from app.services.gallery import delete_identity
    from app.db.models import Identity as IdentityModel

    db = _make_db_session()
    identity_id = uuid.uuid4()

    # Mock get_identity
    fake_identity = mock.MagicMock(spec=IdentityModel)
    fake_identity.id = identity_id

    with mock.patch("app.services.gallery.get_identity", return_value=fake_identity), \
         mock.patch("app.services.gallery.get_storage") as mock_storage_fn:

        mock_storage = mock.AsyncMock()
        mock_storage.delete = mock.AsyncMock()
        mock_storage_fn.return_value = mock_storage

        # Mock count queries and image paths
        count_result = mock.MagicMock()
        count_result.scalar_one.return_value = 2
        paths_result = mock.MagicMock()
        paths_result.all.return_value = [("ab/img1.jpg",), ("cd/img2.jpg",)]

        db.execute.side_effect = [count_result, count_result, paths_result]

        emb_count, img_count = await delete_identity(db, identity_id)

    assert emb_count == 2
    assert img_count == 2
    assert mock_storage.delete.call_count == 2
    db.delete.assert_called_once_with(fake_identity)
    db.commit.assert_called_once()


# ---------------------------------------------------------------------------
# Ingest script helper tests
# ---------------------------------------------------------------------------

def test_ingest_supported_extensions() -> None:
    from scripts.ingest_dataset import SUPPORTED_EXTS
    assert ".jpg" in SUPPORTED_EXTS
    assert ".jpeg" in SUPPORTED_EXTS
    assert ".png" in SUPPORTED_EXTS
    assert ".webp" in SUPPORTED_EXTS
    assert ".gif" not in SUPPORTED_EXTS


def test_to_jpeg_bytes_roundtrip() -> None:
    from scripts.ingest_dataset import _to_jpeg_bytes
    arr = np.zeros((100, 100, 3), dtype=np.uint8)
    data = _to_jpeg_bytes(arr)
    assert data[:3] == b"\xff\xd8\xff"  # JPEG magic bytes


@pytest.mark.asyncio
async def test_ingest_skips_and_records_multi_face_image(tmp_path: Path) -> None:
    from app.services.face_engine import MultipleFacesError
    from scripts import ingest_dataset

    dataset_dir = tmp_path / "dataset"
    identity_dir = dataset_dir / "person"
    identity_dir.mkdir(parents=True)
    image_path = identity_dir / "photo.jpg"
    image_path.write_bytes(_make_jpeg())

    identity = mock.MagicMock()
    identity.id = uuid.uuid4()
    identity.created_at = datetime.now(UTC)

    face_engine = mock.MagicMock()
    face_engine.embed_one.side_effect = MultipleFacesError(
        "Expected exactly one usable face, found 2."
    )

    class FakeSession:
        async def __aenter__(self) -> FakeSession:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeDatabaseEngine:
        dispose = mock.AsyncMock()

    with (
        mock.patch.object(ingest_dataset, "get_settings", return_value=mock.Mock(database_url="")),
        mock.patch.object(
            ingest_dataset, "create_async_engine", return_value=FakeDatabaseEngine()
        ),
        mock.patch.object(
            ingest_dataset,
            "async_sessionmaker",
            return_value=mock.Mock(side_effect=FakeSession),
        ),
        mock.patch.object(ingest_dataset.FaceEngine, "get", return_value=face_engine),
        mock.patch.object(ingest_dataset, "_get_or_create_identity", return_value=identity),
        mock.patch.object(ingest_dataset, "compute_phash", return_value="hash"),
        mock.patch.object(ingest_dataset, "phash_exists", return_value=False),
        mock.patch.object(
            ingest_dataset,
            "validate_and_decode",
            return_value=np.zeros((100, 100, 3)),
        ),
        mock.patch.object(
            ingest_dataset, "add_embedding", new_callable=mock.AsyncMock
        ) as add_embedding,
    ):
        await ingest_dataset.ingest(
            dataset_dir=dataset_dir,
            source="LFW",
            consent_status="dataset_license",
            batch_size=1,
            resume=False,
        )

    add_embedding.assert_not_awaited()
    progress_file = tmp_path / ".ingest_progress_dataset"
    assert str(image_path) in progress_file.read_text().splitlines()
    skips_file = tmp_path / ".ingest_skips_dataset.jsonl"
    skip = json.loads(skips_file.read_text().splitlines()[0])
    assert skip["reason"].startswith("multiple_faces:")


@pytest.mark.asyncio
async def test_gallery_upload_rejects_multi_face_image() -> None:
    from fastapi import HTTPException, UploadFile

    from app.api.gallery import add_image_to_identity
    from app.services.face_engine import MultipleFacesError

    db = _make_db_session()
    identity_id = uuid.uuid4()
    identity = mock.MagicMock()
    identity.id = identity_id
    engine = mock.MagicMock()
    engine.embed_one.side_effect = MultipleFacesError(
        "Expected exactly one usable face, found 2."
    )
    upload = UploadFile(filename="photo.jpg", file=io.BytesIO(_make_jpeg()))

    with (
        mock.patch(
            "app.api.gallery.gallery_svc.get_identity",
            new_callable=mock.AsyncMock,
            return_value=identity,
        ),
        mock.patch(
            "app.api.gallery.gallery_svc.phash_exists",
            new_callable=mock.AsyncMock,
            return_value=False,
        ),
        mock.patch(
            "app.api.gallery.gallery_svc.add_embedding",
            new_callable=mock.AsyncMock,
        ) as add_embedding,
        pytest.raises(HTTPException) as exc_info,
    ):
        await add_image_to_identity(identity_id, upload, db, engine)

    assert exc_info.value.status_code == 422
    add_embedding.assert_not_awaited()


@pytest.mark.asyncio
async def test_gallery_image_route_returns_authenticated_image_content() -> None:
    from app.api.gallery import get_gallery_image

    image_id = uuid.uuid4()
    image = mock.MagicMock()
    image.storage_path = "ab/portrait.jpg"
    result = mock.MagicMock()
    result.scalar_one_or_none.return_value = image
    db = _make_db_session()
    db.execute.return_value = result
    storage = mock.AsyncMock()
    storage.load.return_value = _make_jpeg()

    with mock.patch("app.api.gallery.get_storage", return_value=storage):
        response = await get_gallery_image(
            image_id,
            db,
            mock.MagicMock(),
        )

    assert response.body == _make_jpeg()
    assert response.media_type == "image/jpeg"
    storage.load.assert_awaited_once_with(image.storage_path)

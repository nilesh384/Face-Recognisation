"""Phase 2 tests: image_utils and FaceEngine (mocked).

No real model download required — FaceEngine is fully mocked.
"""
from __future__ import annotations

import io
import unittest.mock as mock

import numpy as np
import pytest
from PIL import Image

from app.services.image_utils import UploadError, sniff_mime, validate_and_decode


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_jpeg(width: int = 100, height: int = 100) -> bytes:
    img = Image.fromarray(np.zeros((height, width, 3), dtype=np.uint8), mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_png(width: int = 100, height: int = 100) -> bytes:
    img = Image.fromarray(np.zeros((height, width, 3), dtype=np.uint8), mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# image_utils tests
# ---------------------------------------------------------------------------

def test_sniff_jpeg() -> None:
    assert sniff_mime(_make_jpeg()) == "image/jpeg"


def test_sniff_png() -> None:
    assert sniff_mime(_make_png()) == "image/png"


def test_sniff_invalid_raises() -> None:
    with pytest.raises(UploadError, match="Unsupported file type"):
        sniff_mime(b"GIF89a...")


def test_validate_and_decode_returns_rgb_array() -> None:
    arr = validate_and_decode(_make_jpeg())
    assert arr.ndim == 3
    assert arr.shape[2] == 3
    assert arr.dtype == np.uint8


def test_validate_too_large_raises() -> None:
    data = _make_jpeg()
    with mock.patch("app.services.image_utils.get_settings") as m:
        cfg = mock.MagicMock()
        cfg.upload_max_bytes = 1  # 1 byte limit
        m.return_value = cfg
        with pytest.raises(UploadError, match="too large"):
            validate_and_decode(data)


def test_validate_resize_large_image() -> None:
    # 200x200 = 40000 px; set max to 10000 → should resize
    arr = validate_and_decode(_make_jpeg(200, 200))
    with mock.patch("app.services.image_utils.get_settings") as m:
        cfg = mock.MagicMock()
        cfg.upload_max_bytes = 10 * 1024 * 1024
        cfg.image_max_pixels = 10_000
        m.return_value = cfg
        result = validate_and_decode(_make_jpeg(200, 200))
    assert result.shape[0] * result.shape[1] <= 10_000 * 1.05  # small tolerance


def test_validate_corrupt_bytes_raises() -> None:
    with pytest.raises(UploadError, match="Cannot decode"):
        # Valid JPEG magic bytes but corrupt body
        validate_and_decode(b"\xff\xd8\xff" + b"\x00" * 50)


# ---------------------------------------------------------------------------
# FaceEngine unit tests (mocked — no model download)
# ---------------------------------------------------------------------------

def _make_mock_face(det_score: float = 0.99, bbox: list[float] | None = None) -> mock.MagicMock:
    f = mock.MagicMock()
    f.det_score = det_score
    f.bbox = np.array(bbox or [10.0, 10.0, 110.0, 110.0])
    f.kps = np.array([[50.0, 50.0]] * 5)
    f.embedding = np.random.randn(512).astype(np.float32)
    return f


def _make_engine_with_mock_app(faces: list) -> object:
    """Return a FaceEngine instance with a mocked internal _app."""
    from app.services.face_engine import FaceEngine

    engine = FaceEngine.__new__(FaceEngine)
    engine._ready = True
    engine._app = mock.MagicMock()
    engine._app.get.return_value = faces
    return engine


def test_detect_returns_faces() -> None:
    from app.services.face_engine import FaceEngine

    engine = _make_engine_with_mock_app([_make_mock_face(0.95)])
    image = np.zeros((200, 200, 3), dtype=np.uint8)
    faces = engine.detect(image)
    assert len(faces) == 1
    assert faces[0].det_score == pytest.approx(0.95)


def test_detect_filters_low_score() -> None:
    engine = _make_engine_with_mock_app([_make_mock_face(0.1)])
    image = np.zeros((200, 200, 3), dtype=np.uint8)
    with mock.patch("app.services.face_engine.get_settings") as m:
        cfg = mock.MagicMock()
        cfg.face_quality_threshold = 0.5
        cfg.face_min_size = 40
        m.return_value = cfg
        faces = engine.detect(image)
    assert faces == []


def test_detect_filters_tiny_face() -> None:
    tiny = _make_mock_face(0.99, bbox=[0.0, 0.0, 10.0, 10.0])  # 10x10 px
    engine = _make_engine_with_mock_app([tiny])
    image = np.zeros((200, 200, 3), dtype=np.uint8)
    with mock.patch("app.services.face_engine.get_settings") as m:
        cfg = mock.MagicMock()
        cfg.face_quality_threshold = 0.5
        cfg.face_min_size = 40
        m.return_value = cfg
        faces = engine.detect(image)
    assert faces == []


def test_embed_returns_normalised_vector() -> None:
    from app.services.face_engine import _l2_normalize

    engine = _make_engine_with_mock_app([_make_mock_face(0.99)])
    image = np.zeros((200, 200, 3), dtype=np.uint8)

    with mock.patch("app.services.face_engine.get_settings") as m, \
         mock.patch("app.services.face_engine._is_blurry", return_value=False):
        cfg = mock.MagicMock()
        cfg.face_quality_threshold = 0.5
        cfg.face_min_size = 40
        cfg.blur_threshold = 80.0
        m.return_value = cfg
        embeddings = engine.embed(image)

    assert len(embeddings) == 1
    norm = float(np.linalg.norm(embeddings[0]))
    assert norm == pytest.approx(1.0, abs=1e-5)


def test_embed_no_face_raises() -> None:
    from app.services.face_engine import NoFaceError

    engine = _make_engine_with_mock_app([])
    image = np.zeros((200, 200, 3), dtype=np.uint8)
    with mock.patch("app.services.face_engine.get_settings") as m:
        cfg = mock.MagicMock()
        cfg.face_quality_threshold = 0.5
        cfg.face_min_size = 40
        cfg.blur_threshold = 80.0
        m.return_value = cfg
        with pytest.raises(NoFaceError):
            engine.embed(image)


def test_embed_single_wrong_index_raises() -> None:
    from app.services.face_engine import NoFaceError

    engine = _make_engine_with_mock_app([_make_mock_face(0.99)])
    image = np.zeros((200, 200, 3), dtype=np.uint8)
    with mock.patch("app.services.face_engine.get_settings") as m, \
         mock.patch("app.services.face_engine._is_blurry", return_value=False):
        cfg = mock.MagicMock()
        cfg.face_quality_threshold = 0.5
        cfg.face_min_size = 40
        cfg.blur_threshold = 80.0
        m.return_value = cfg
        with pytest.raises(NoFaceError, match="face_index=5"):
            engine.embed_single(image, face_index=5)


def test_embed_one_rejects_multiple_usable_faces() -> None:
    from app.services.face_engine import MultipleFacesError

    engine = _make_engine_with_mock_app(
        [_make_mock_face(0.99), _make_mock_face(0.98, bbox=[120.0, 10.0, 220.0, 110.0])]
    )
    image = np.zeros((240, 240, 3), dtype=np.uint8)
    with mock.patch("app.services.face_engine.get_settings") as m, \
         mock.patch("app.services.face_engine._is_blurry", return_value=False):
        cfg = mock.MagicMock()
        cfg.face_quality_threshold = 0.5
        cfg.face_min_size = 40
        cfg.blur_threshold = 80.0
        m.return_value = cfg
        with pytest.raises(MultipleFacesError, match="found 2"):
            engine.embed_one(image)


def test_embed_one_returns_embedding_for_single_face() -> None:
    engine = _make_engine_with_mock_app([_make_mock_face(0.99)])
    image = np.zeros((200, 200, 3), dtype=np.uint8)
    with mock.patch("app.services.face_engine.get_settings") as m, \
         mock.patch("app.services.face_engine._is_blurry", return_value=False):
        cfg = mock.MagicMock()
        cfg.face_quality_threshold = 0.5
        cfg.face_min_size = 40
        cfg.blur_threshold = 80.0
        m.return_value = cfg
        embedding = engine.embed_one(image)

    assert embedding.shape == (512,)


def test_l2_normalize_unit_vector() -> None:
    from app.services.face_engine import _l2_normalize

    v = np.array([3.0, 4.0])
    n = _l2_normalize(v)
    assert np.linalg.norm(n) == pytest.approx(1.0)


def test_l2_normalize_zero_vector() -> None:
    from app.services.face_engine import _l2_normalize

    v = np.zeros(512)
    n = _l2_normalize(v)
    assert np.all(n == 0)


def test_is_blurry_sharp_image() -> None:
    from app.services.face_engine import _is_blurry

    # Checkerboard pattern — high Laplacian variance
    row_a = np.array(([0, 255] * 10), dtype=np.uint8)
    row_b = np.array(([255, 0] * 10), dtype=np.uint8)
    board = np.tile(np.vstack([row_a, row_b]), (10, 4)).astype(np.uint8)
    bgr = np.stack([board, board, board], axis=-1)
    assert not _is_blurry(bgr, threshold=80.0)


def test_is_blurry_flat_image() -> None:
    from app.services.face_engine import _is_blurry

    flat = np.full((100, 100, 3), 128, dtype=np.uint8)
    assert _is_blurry(flat, threshold=80.0)

"""FaceEngine: singleton wrapping InsightFace buffalo_l."""
from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass, field

import cv2
import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Semaphore caps concurrent CPU inference tasks across all async workers
_inference_sem: asyncio.Semaphore | None = None


def get_inference_semaphore() -> asyncio.Semaphore:
    global _inference_sem
    if _inference_sem is None:
        _inference_sem = asyncio.Semaphore(get_settings().face_engine_concurrency)
    return _inference_sem


@dataclass
class DetectedFace:
    bbox: list[float]          # [x1, y1, x2, y2]
    landmarks: list[list[float]]  # 5 keypoints [[x,y], ...]
    det_score: float
    embedding: np.ndarray | None = field(default=None, repr=False)


class FaceEngineError(RuntimeError):
    """Raised for unrecoverable engine errors."""


class NoFaceError(ValueError):
    """Raised when no face passes quality filters."""


class MultipleFacesError(ValueError):
    """Raised when a caller requires exactly one usable face."""


class FaceEngine:
    """Thread-safe singleton. Call FaceEngine.get() to obtain the instance."""

    _instance: FaceEngine | None = None
    _lock: threading.Lock = threading.Lock()

    def __init__(self) -> None:
        self._app: object | None = None  # insightface.app.FaceAnalysis
        self._ready = False

    # ------------------------------------------------------------------
    # Singleton access
    # ------------------------------------------------------------------
    @classmethod
    def get(cls) -> "FaceEngine":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
                    cls._instance._load()
        return cls._instance

    # ------------------------------------------------------------------
    # Model loading
    # ------------------------------------------------------------------
    def _load(self) -> None:
        import insightface
        from insightface.app import FaceAnalysis

        settings = get_settings()
        logger.info("loading_face_engine", model=settings.insightface_model)

        self._app = FaceAnalysis(
            name=settings.insightface_model,
            root=settings.insightface_root,
            providers=settings.onnx_providers_list,
        )
        # det_size must be a multiple of 32; 640x640 is the recommended default
        self._app.prepare(ctx_id=0, det_size=(640, 640))  # type: ignore[union-attr]
        self._ready = True
        logger.info("face_engine_ready", model=settings.insightface_model)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def detect(self, image: np.ndarray) -> list[DetectedFace]:
        """Detect faces and return all that pass quality/size filters.

        Args:
            image: RGB uint8 numpy array (HWC).

        Returns:
            List of DetectedFace sorted by det_score descending.
            May be empty if no face passes filters.
        """
        self._ensure_ready()
        settings = get_settings()

        bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        raw_faces = self._app.get(bgr)  # type: ignore[union-attr]

        results: list[DetectedFace] = []
        for f in raw_faces:
            score = float(f.det_score)
            if score < settings.face_quality_threshold:
                logger.debug("face_skipped_low_score", score=score)
                continue

            x1, y1, x2, y2 = f.bbox.tolist()
            w, h = x2 - x1, y2 - y1
            if w < settings.face_min_size or h < settings.face_min_size:
                logger.debug("face_skipped_too_small", w=w, h=h)
                continue

            landmarks = f.kps.tolist() if f.kps is not None else []
            results.append(DetectedFace(bbox=[x1, y1, x2, y2], landmarks=landmarks, det_score=score))

        results.sort(key=lambda x: x.det_score, reverse=True)
        return results

    def embed(self, image: np.ndarray) -> list[np.ndarray]:
        """Detect faces and return one L2-normalised 512-d embedding per face.

        Args:
            image: RGB uint8 numpy array (HWC).

        Returns:
            List of 512-d float32 arrays, one per detected face.

        Raises:
            NoFaceError: if no face passes quality filters.
        """
        self._ensure_ready()
        settings = get_settings()

        bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        raw_faces = self._app.get(bgr)  # type: ignore[union-attr]

        embeddings: list[np.ndarray] = []
        for f in raw_faces:
            if float(f.det_score) < settings.face_quality_threshold:
                continue
            x1, y1, x2, y2 = f.bbox.tolist()
            if (x2 - x1) < settings.face_min_size or (y2 - y1) < settings.face_min_size:
                continue
            if f.embedding is None:
                continue

            # Check blur on the face crop
            crop = _crop_face(bgr, f.bbox)
            if _is_blurry(crop, settings.blur_threshold):
                logger.debug("face_skipped_blurry")
                continue

            emb = _l2_normalize(f.embedding)
            embeddings.append(emb)

        if not embeddings:
            raise NoFaceError("No usable face found in the image.")

        return embeddings

    def embed_single(self, image: np.ndarray, face_index: int = 0) -> np.ndarray:
        """Return embedding for one face by index (sorted by det_score desc).

        Raises:
            NoFaceError: if face_index is out of range.
        """
        embeddings = self.embed(image)
        if face_index >= len(embeddings):
            raise NoFaceError(
                f"face_index={face_index} requested but only {len(embeddings)} face(s) found."
            )
        return embeddings[face_index]

    def embed_one(self, image: np.ndarray) -> np.ndarray:
        """Return an embedding only when exactly one detectable face is present."""
        faces = self.detect(image)
        if len(faces) > 1:
            raise MultipleFacesError(
                f"Expected exactly one usable face, found {len(faces)}."
            )
        if not faces:
            raise NoFaceError("No usable face found in the image.")

        embeddings = self.embed(image)
        return embeddings[0]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _ensure_ready(self) -> None:
        if not self._ready:
            raise FaceEngineError("FaceEngine is not initialised.")


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _l2_normalize(v: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(v)
    return v / norm if norm > 0 else v


def _crop_face(bgr: np.ndarray, bbox: np.ndarray) -> np.ndarray:
    x1, y1, x2, y2 = (int(c) for c in bbox)
    h, w = bgr.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    return bgr[y1:y2, x1:x2]


def _is_blurry(crop: np.ndarray, threshold: float) -> bool:
    if crop.size == 0:
        return True
    grey = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    variance = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    return variance < threshold

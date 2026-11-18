"""Upload validation: MIME sniffing, size limits, safe image decode."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings

# Allowed MIME types detected by magic bytes
_ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}

# Magic-byte signatures: (offset, bytes)
_MAGIC: list[tuple[int, bytes, str]] = [
    (0, b"\xff\xd8\xff", "image/jpeg"),
    (0, b"\x89PNG\r\n\x1a\n", "image/png"),
    (0, b"RIFF", "image/webp"),  # RIFF....WEBP checked below
]


class UploadError(ValueError):
    """Raised when an uploaded file fails validation."""


def sniff_mime(data: bytes) -> str:
    for offset, magic, mime in _MAGIC:
        if data[offset : offset + len(magic)] == magic:
            if mime == "image/webp" and data[8:12] != b"WEBP":
                continue
            return mime
    raise UploadError("Unsupported file type. Allowed: JPEG, PNG, WebP.")


def validate_and_decode(data: bytes) -> np.ndarray:
    """Validate upload bytes and return an RGB numpy array (HWC, uint8)."""
    settings = get_settings()

    if len(data) > settings.upload_max_bytes:
        raise UploadError(
            f"File too large: {len(data)} bytes (max {settings.upload_max_bytes})."
        )

    mime = sniff_mime(data)
    if mime not in _ALLOWED_MIMES:
        raise UploadError(f"Unsupported MIME type: {mime}.")

    try:
        img = Image.open(io.BytesIO(data))
        img.verify()  # catches truncated files
    except (UnidentifiedImageError, Exception) as exc:
        raise UploadError(f"Cannot decode image: {exc}") from exc

    # Re-open after verify() (verify() closes the file)
    img = Image.open(io.BytesIO(data))

    # Apply EXIF orientation
    img = _apply_exif_rotation(img)

    # Convert to RGB (handles RGBA, palette, greyscale)
    img = img.convert("RGB")

    # Resize if too large (preserves aspect ratio)
    max_px = settings.image_max_pixels
    w, h = img.size
    if w * h > max_px:
        scale = (max_px / (w * h)) ** 0.5
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    return np.array(img, dtype=np.uint8)


def _apply_exif_rotation(img: Image.Image) -> Image.Image:
    try:
        exif = img.getexif()
        orientation = exif.get(0x0112, 1)  # 0x0112 = Orientation tag
        _ROTATIONS = {3: 180, 6: 270, 8: 90}
        if orientation in _ROTATIONS:
            img = img.rotate(_ROTATIONS[orientation], expand=True)
    except Exception:
        pass
    return img

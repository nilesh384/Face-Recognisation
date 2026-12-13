"""Perceptual hashing for duplicate image detection."""
from __future__ import annotations

import io

import imagehash
from PIL import Image


def compute_phash(data: bytes, hash_size: int = 16) -> str:
    """Return a hex perceptual hash string for the given image bytes."""
    img = Image.open(io.BytesIO(data)).convert("RGB")
    return str(imagehash.phash(img, hash_size=hash_size))


def are_duplicates(hash_a: str, hash_b: str, threshold: int = 8) -> bool:
    """Return True if two phash strings are within the Hamming threshold."""
    a = imagehash.hex_to_hash(hash_a)
    b = imagehash.hex_to_hash(hash_b)
    return (a - b) <= threshold

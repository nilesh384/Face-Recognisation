"""Abstract storage interface + local-disk implementation.

Swap for S3/MinIO by implementing StorageBackend and updating get_storage().
"""
from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import get_settings


class StorageBackend(ABC):
    @abstractmethod
    async def save(self, data: bytes, filename: str) -> str:
        """Persist bytes and return the storage path."""

    @abstractmethod
    async def load(self, path: str) -> bytes:
        """Load bytes from a storage path."""

    @abstractmethod
    async def delete(self, path: str) -> None:
        """Delete a stored file."""

    @abstractmethod
    def url(self, path: str) -> str:
        """Return a URL/reference suitable for API responses."""


class LocalStorage(StorageBackend):
    def __init__(self, base_path: str) -> None:
        self._base = Path(base_path)
        self._base.mkdir(parents=True, exist_ok=True)

    async def save(self, data: bytes, filename: str) -> str:
        # Prefix with a UUID bucket to avoid huge flat directories
        bucket = str(uuid.uuid4())[:2]
        dest = self._base / bucket / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return str(dest.relative_to(self._base))

    async def load(self, path: str) -> bytes:
        return (self._base / path).read_bytes()

    async def delete(self, path: str) -> None:
        target = self._base / path
        if target.exists():
            target.unlink()

    def url(self, path: str) -> str:
        return f"/static/{path}"


_storage: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is None:
        settings = get_settings()
        _storage = LocalStorage(settings.storage_local_path)
    return _storage

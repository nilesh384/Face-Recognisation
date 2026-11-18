"""FastAPI dependency for FaceEngine.

Runs the blocking model load in a thread pool so it doesn't block the event loop.
"""
from __future__ import annotations

import asyncio
from functools import lru_cache

from app.services.face_engine import FaceEngine


async def get_face_engine() -> FaceEngine:
    """Dependency: returns the singleton FaceEngine, loading it if needed."""
    loop = asyncio.get_event_loop()
    engine = await loop.run_in_executor(None, FaceEngine.get)
    return engine

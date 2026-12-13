from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


ConfidenceBand = Literal["high", "medium", "low"]


class SearchRequest(BaseModel):
    face_index: int = Field(0, ge=0, description="Which face to use if multiple detected")
    top_k: int = Field(10, ge=1, le=100)
    threshold: float | None = Field(None, ge=0.0, le=1.0, description="Override default threshold")
    case_id: uuid.UUID | None = None


class SearchMatch(BaseModel):
    rank: int
    identity_id: uuid.UUID
    name: str
    score: float = Field(description="Cosine similarity 0-1")
    confidence: ConfidenceBand
    source: str
    consent_status: str
    thumbnail_url: str | None
    details: dict | None = None  # PersonDetails as dict


class SearchResponse(BaseModel):
    search_id: uuid.UUID
    matched: bool
    message: str
    query_face_index: int
    faces_detected: int
    threshold_used: float
    results: list[SearchMatch]
    created_at: datetime

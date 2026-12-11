from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


ConsentStatus = Literal["public_figure", "dataset_license", "explicit_consent"]


class IdentityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=255)
    consent_status: ConsentStatus
    metadata: dict | None = None


class IdentityResponse(BaseModel):
    id: uuid.UUID
    name: str
    source: str
    consent_status: str
    embedding_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class IdentityListResponse(BaseModel):
    items: list[IdentityResponse]
    total: int
    page: int
    page_size: int


class DeleteResponse(BaseModel):
    deleted_identity_id: uuid.UUID
    embeddings_removed: int
    images_removed: int

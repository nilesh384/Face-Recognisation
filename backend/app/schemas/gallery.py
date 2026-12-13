from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


ConsentStatus = Literal["public_figure", "dataset_license", "explicit_consent"]


class PersonDetails(BaseModel):
    """Structured details about a person. All fields optional.
    Use `extra` for anything not listed here."""
    dob: date | None = None                          # date of birth
    nationality: str | None = None
    gender: str | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    eye_color: str | None = None
    hair_color: str | None = None
    aliases: list[str] = Field(default_factory=list) # known aliases / other names
    id_numbers: dict[str, str] = Field(default_factory=dict)  # e.g. {"passport": "X123"}
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    occupation: str | None = None
    organization: str | None = None
    notes: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)  # anything else


class IdentityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=255)
    consent_status: ConsentStatus
    details: PersonDetails | None = None


class IdentityUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    source: str | None = None
    consent_status: ConsentStatus | None = None
    details: PersonDetails | None = None


class IdentityResponse(BaseModel):
    id: uuid.UUID
    name: str
    source: str
    consent_status: str
    embedding_count: int
    created_at: datetime
    details: PersonDetails | None = None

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

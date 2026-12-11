from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


CaseStatus = Literal["open", "closed", "archived"]
ResultTag = Literal["confirmed", "rejected", "uncertain"]


class CaseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None


class CaseUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    status: CaseStatus | None = None


class CaseResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: str
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class CaseListResponse(BaseModel):
    items: list[CaseResponse]
    total: int
    page: int
    page_size: int


class NoteCreate(BaseModel):
    content: str = Field(min_length=1)


class NoteResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    author_id: uuid.UUID
    content: str
    created_at: datetime
    model_config = {"from_attributes": True}


class TagResultRequest(BaseModel):
    tag: ResultTag
    reason: str | None = None


class ClusterRequest(BaseModel):
    threshold: float = Field(0.55, ge=0.0, le=1.0,
                             description="Cosine similarity threshold for grouping faces")


class ClusterFace(BaseModel):
    image_index: int
    face_index: int
    embedding: list[float]


class ClusterGroup(BaseModel):
    cluster_id: int
    face_count: int
    representative_image_index: int


class ClusterResponse(BaseModel):
    groups: list[ClusterGroup]
    total_faces: int
    total_clusters: int

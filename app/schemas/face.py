from __future__ import annotations

from pydantic import BaseModel, Field


class DetectedFaceSchema(BaseModel):
    face_index: int
    bbox: list[float] = Field(description="[x1, y1, x2, y2] in pixels")
    landmarks: list[list[float]] = Field(description="5 keypoints [[x,y], ...]")
    det_score: float = Field(description="Detection confidence 0-1")


class DetectResponse(BaseModel):
    faces: list[DetectedFaceSchema]
    count: int


class EmbedResponse(BaseModel):
    face_index: int
    embedding: list[float] = Field(description="L2-normalised 512-d ArcFace vector")

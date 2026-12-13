"""Debug endpoint: detect faces in an uploaded image.

POST /detect  — returns bounding boxes, landmarks, and detection scores.
Not intended for production use; protected by admin role in Phase 7.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.db.models import User
from app.schemas.face import DetectedFaceSchema, DetectResponse
from app.services.auth import get_current_user, require_role
from app.services.dependencies import get_face_engine
from app.services.face_engine import FaceEngine
from app.services.image_utils import UploadError, validate_and_decode

router = APIRouter(prefix="/detect", tags=["face-engine"])


@router.post("", response_model=DetectResponse)
async def detect_faces(
    file: UploadFile = File(...),
    engine: FaceEngine = Depends(get_face_engine),
    _: User = Depends(require_role("admin")),
) -> DetectResponse:
    data = await file.read()
    try:
        image = validate_and_decode(data)
    except UploadError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    faces = engine.detect(image)
    return DetectResponse(
        faces=[
            DetectedFaceSchema(
                face_index=i,
                bbox=f.bbox,
                landmarks=f.landmarks,
                det_score=f.det_score,
            )
            for i, f in enumerate(faces)
        ],
        count=len(faces),
    )

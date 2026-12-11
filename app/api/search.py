"""Search router: POST /search."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import User
from app.db.session import get_db
from app.schemas.search import SearchMatch, SearchResponse
from app.services.auth import get_current_user
from app.services.dependencies import get_face_engine
from app.services.face_engine import FaceEngine, NoFaceError
from app.services.image_utils import UploadError, validate_and_decode
from app.services.search import (
    RawMatch,
    confidence_band,
    save_query_image,
    save_search,
    vector_search,
)
from app.storage.local import get_storage

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def search_faces(
    file: UploadFile = File(..., description="Image containing the face to search"),
    face_index: int = Form(0, ge=0, description="Which face to use if multiple detected"),
    top_k: int = Form(10, ge=1, le=100),
    threshold: float | None = Form(None, ge=0.0, le=1.0),
    case_id: uuid.UUID | None = Form(None),
    db: AsyncSession = Depends(get_db),
    engine: FaceEngine = Depends(get_face_engine),
    current_user: User = Depends(get_current_user),
) -> SearchResponse:
    settings = get_settings()
    effective_threshold = threshold if threshold is not None else settings.default_search_threshold

    # 1. Validate + decode upload
    data = await file.read()
    try:
        image = validate_and_decode(data)
    except UploadError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    # 2. Detect all faces first so we can report faces_detected
    detected = engine.detect(image)
    faces_detected = len(detected)

    if faces_detected == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No face detected in the uploaded image.",
        )

    if face_index >= faces_detected:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"face_index={face_index} requested but only {faces_detected} face(s) detected.",
        )

    # 3. Extract embedding for the chosen face (run in thread pool — CPU heavy)
    loop = asyncio.get_event_loop()
    try:
        embedding = await loop.run_in_executor(
            None, engine.embed_single, image, face_index
        )
    except NoFaceError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    # 4. Save query image (non-blocking)
    query_image_id = await save_query_image(db, data, current_user.id)

    # 5. Query pgvector
    matches = await vector_search(db, embedding, top_k, effective_threshold)

    # 6. Persist search record
    search = await save_search(
        db,
        user_id=current_user.id,
        embedding=embedding,
        matches=matches,
        top_k=top_k,
        threshold=effective_threshold,
        face_index=face_index,
        case_id=case_id,
        query_image_id=query_image_id,
    )

    # 7. Build response
    storage = get_storage()
    matched = len(matches) > 0

    result_items = [
        SearchMatch(
            rank=i + 1,
            identity_id=m.identity_id,
            name=m.name,
            score=round(m.score, 4),
            confidence=confidence_band(m.score),
            source=m.source,
            consent_status=m.consent_status,
            thumbnail_url=storage.url(m.image_path) if m.image_path else None,
        )
        for i, m in enumerate(matches)
    ]

    return SearchResponse(
        search_id=search.id,
        matched=matched,
        message=(
            f"Found {len(matches)} match(es)."
            if matched
            else "No confident match found below the similarity threshold."
        ),
        query_face_index=face_index,
        faces_detected=faces_detected,
        threshold_used=effective_threshold,
        results=result_items,
        created_at=search.created_at,
    )


@router.get("/{search_id}", response_model=SearchResponse)
async def get_search(
    search_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """Retrieve a previously saved search by ID."""
    from sqlalchemy import select
    from app.db.models import Search, SearchResult, Identity

    result = await db.execute(
        select(Search).where(Search.id == search_id)
    )
    search = result.scalar_one_or_none()
    if search is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Search not found.")

    results_q = await db.execute(
        select(SearchResult, Identity)
        .join(Identity, Identity.id == SearchResult.identity_id)
        .where(SearchResult.search_id == search_id)
        .order_by(SearchResult.rank)
    )
    rows = results_q.all()

    storage = get_storage()
    result_items = [
        SearchMatch(
            rank=sr.rank,
            identity_id=sr.identity_id,
            name=identity.name,
            score=round(sr.score, 4),
            confidence=confidence_band(sr.score),
            source=identity.source,
            consent_status=identity.consent_status,
            thumbnail_url=None,
        )
        for sr, identity in rows
    ]

    return SearchResponse(
        search_id=search.id,
        matched=len(result_items) > 0,
        message=f"Found {len(result_items)} match(es)." if result_items else "No match found.",
        query_face_index=search.face_index,
        faces_detected=1,
        threshold_used=search.threshold,
        results=result_items,
        created_at=search.created_at,
    )

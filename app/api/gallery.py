"""Gallery router: identity CRUD + delete-my-data."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Image, User
from app.db.session import get_db
from app.schemas.gallery import (
    DeleteResponse,
    IdentityCreate,
    IdentityListResponse,
    IdentityResponse,
    IdentityUpdate,
)
from app.services import gallery as gallery_svc
from app.services.auth import get_current_user
from app.services.dependencies import get_face_engine
from app.services.face_engine import FaceEngine, MultipleFacesError, NoFaceError
from app.services.image_utils import UploadError, validate_and_decode
from app.services.phash import compute_phash
from app.storage.local import get_storage

router = APIRouter(prefix="/gallery", tags=["gallery"])


def _image_media_type(data: bytes) -> str:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Stored image has an unsupported format.",
    )


def _to_response(identity, count: int) -> IdentityResponse:
    return IdentityResponse(
        id=identity.id,
        name=identity.name,
        source=identity.source,
        consent_status=identity.consent_status,
        embedding_count=count,
        created_at=identity.created_at,
        details=gallery_svc.details_from_identity(identity),
    )


@router.post("/identities", response_model=IdentityResponse, status_code=status.HTTP_201_CREATED)
async def create_identity(
    data: IdentityCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> IdentityResponse:
    identity = await gallery_svc.create_identity(db, data)
    return _to_response(identity, 0)


@router.get("/identities", response_model=IdentityListResponse)
async def list_identities(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> IdentityListResponse:
    identities, total = await gallery_svc.list_identities(db, page, page_size)
    items = []
    for identity in identities:
        count = await gallery_svc.embedding_count(db, identity.id)
        items.append(_to_response(identity, count))
    return IdentityListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/identities/{identity_id}", response_model=IdentityResponse)
async def get_identity(
    identity_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> IdentityResponse:
    identity = await gallery_svc.get_identity(db, identity_id)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Identity not found.")
    count = await gallery_svc.embedding_count(db, identity.id)
    return _to_response(identity, count)


@router.get("/images/{image_id}")
async def get_gallery_image(
    image_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Response:
    result = await db.execute(
        select(Image).where(
            Image.id == image_id,
            Image.identity_id.is_not(None),
            Image.is_query.is_(False),
        )
    )
    image = result.scalar_one_or_none()
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gallery image not found.")

    try:
        data = await get_storage().load(image.storage_path)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored gallery image not found.",
        ) from exc
    return Response(content=data, media_type=_image_media_type(data))


@router.patch("/identities/{identity_id}", response_model=IdentityResponse)
async def update_identity(
    identity_id: uuid.UUID,
    data: IdentityUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> IdentityResponse:
    identity = await gallery_svc.get_identity(db, identity_id)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Identity not found.")
    identity = await gallery_svc.update_identity(db, identity, data)
    count = await gallery_svc.embedding_count(db, identity.id)
    return _to_response(identity, count)


@router.post("/identities/{identity_id}/images", response_model=dict)
async def add_image_to_identity(
    identity_id: uuid.UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    engine: FaceEngine = Depends(get_face_engine),
    _: User = Depends(get_current_user),
) -> dict:
    identity = await gallery_svc.get_identity(db, identity_id)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Identity not found.")

    data = await file.read()
    try:
        image = validate_and_decode(data)
    except UploadError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    phash = compute_phash(data)
    if await gallery_svc.phash_exists(db, phash, identity_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate image.")

    try:
        embedding = engine.embed_one(image)
    except NoFaceError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except MultipleFacesError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    emb = await gallery_svc.add_embedding(
        db, identity_id=identity_id, embedding=embedding,
        image_data=data, quality_score=None, phash=phash,
    )
    return {"embedding_id": str(emb.id), "identity_id": str(identity_id)}


@router.delete("/identities/{identity_id}", response_model=DeleteResponse)
async def delete_identity(
    identity_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> DeleteResponse:
    identity = await gallery_svc.get_identity(db, identity_id)
    if identity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Identity not found.")
    emb_count, img_count = await gallery_svc.delete_identity(db, identity_id)
    return DeleteResponse(
        deleted_identity_id=identity_id,
        embeddings_removed=emb_count,
        images_removed=img_count,
    )

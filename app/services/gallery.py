"""Gallery service: identity and embedding CRUD."""
from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import FaceEmbedding, Identity, Image
from app.schemas.gallery import IdentityCreate, IdentityUpdate, PersonDetails
from app.storage.local import get_storage

logger = get_logger(__name__)


def _details_to_metadata(details: PersonDetails | None) -> dict | None:
    if details is None:
        return None
    return details.model_dump(mode="json", exclude_none=True, exclude_unset=True)


def details_from_identity(identity: Identity) -> PersonDetails | None:
    if not identity.metadata_:
        return None
    try:
        return PersonDetails.model_validate(identity.metadata_)
    except Exception:
        return None


async def create_identity(db: AsyncSession, data: IdentityCreate) -> Identity:
    identity = Identity(
        name=data.name,
        source=data.source,
        consent_status=data.consent_status,
        metadata_=_details_to_metadata(data.details),
    )
    db.add(identity)
    await db.commit()
    await db.refresh(identity)
    logger.info("identity_created", identity_id=str(identity.id), name=identity.name)
    return identity


async def update_identity(db: AsyncSession, identity: Identity, data: IdentityUpdate) -> Identity:
    if data.name is not None:
        identity.name = data.name
    if data.source is not None:
        identity.source = data.source
    if data.consent_status is not None:
        identity.consent_status = data.consent_status
    if data.details is not None:
        # Merge supplied fields so omitted values are preserved and explicit nulls clear fields.
        existing = dict(identity.metadata_ or {})
        updates = data.details.model_dump(mode="json", exclude_unset=True)
        for key, value in updates.items():
            if value is None:
                existing.pop(key, None)
            else:
                existing[key] = value
        identity.metadata_ = existing or None
    await db.commit()
    await db.refresh(identity)
    return identity


async def get_identity(db: AsyncSession, identity_id: uuid.UUID) -> Identity | None:
    result = await db.execute(select(Identity).where(Identity.id == identity_id))
    return result.scalar_one_or_none()


async def list_identities(
    db: AsyncSession, page: int = 1, page_size: int = 50
) -> tuple[list[Identity], int]:
    offset = (page - 1) * page_size
    total_result = await db.execute(select(func.count()).select_from(Identity))
    total = total_result.scalar_one()
    result = await db.execute(
        select(Identity).order_by(Identity.created_at.desc()).offset(offset).limit(page_size)
    )
    return list(result.scalars().all()), total


async def add_embedding(
    db: AsyncSession,
    identity_id: uuid.UUID,
    embedding: np.ndarray,
    image_data: bytes | None = None,
    quality_score: float | None = None,
    phash: str | None = None,
) -> FaceEmbedding:
    """Store an embedding and optionally its source image."""
    image_id: uuid.UUID | None = None

    if image_data is not None:
        storage = get_storage()
        filename = f"{uuid.uuid4()}.jpg"
        storage_path = await storage.save(image_data, filename)
        image = Image(
            identity_id=identity_id,
            storage_path=storage_path,
            phash=phash,
            is_query=False,
        )
        db.add(image)
        await db.flush()  # get image.id without committing
        image_id = image.id

    emb = FaceEmbedding(
        identity_id=identity_id,
        embedding=embedding.tolist(),
        image_id=image_id,
        quality_score=quality_score,
    )
    db.add(emb)
    await db.commit()
    return emb


async def embedding_count(db: AsyncSession, identity_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count()).select_from(FaceEmbedding).where(
            FaceEmbedding.identity_id == identity_id
        )
    )
    return result.scalar_one()


async def phash_exists(
    db: AsyncSession, phash: str, identity_id: uuid.UUID
) -> bool:
    result = await db.execute(
        select(Image.id).where(
            Image.phash == phash, Image.identity_id == identity_id
        )
    )
    return result.scalar_one_or_none() is not None


async def delete_identity(
    db: AsyncSession, identity_id: uuid.UUID
) -> tuple[int, int]:
    """Delete identity + all embeddings + all images. Returns (emb_count, img_count)."""
    identity = await get_identity(db, identity_id)
    if identity is None:
        return 0, 0

    # Count before delete for the response
    emb_result = await db.execute(
        select(func.count()).select_from(FaceEmbedding).where(
            FaceEmbedding.identity_id == identity_id
        )
    )
    emb_count = emb_result.scalar_one()

    img_result = await db.execute(
        select(func.count()).select_from(Image).where(Image.identity_id == identity_id)
    )
    img_count = img_result.scalar_one()

    # Delete stored image files
    storage = get_storage()
    images_result = await db.execute(
        select(Image.storage_path).where(Image.identity_id == identity_id)
    )
    for (path,) in images_result.all():
        await storage.delete(path)

    await db.delete(identity)  # cascades to embeddings + images
    await db.commit()

    logger.info(
        "identity_deleted",
        identity_id=str(identity_id),
        embeddings=emb_count,
        images=img_count,
    )
    return emb_count, img_count

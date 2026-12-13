"""Search service: pgvector ANN query + result grouping + DB persistence."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import Image, Search, SearchResult
from app.storage.local import get_storage

logger = get_logger(__name__)

ConfidenceBand = Literal["high", "medium", "low"]

# Threshold documentation:
# These bands were chosen based on ArcFace cosine similarity distributions:
#   - Genuine pairs (same person) cluster around 0.6-0.9
#   - Impostor pairs (different people) cluster around 0.0-0.4
#   - 0.65+ = high confidence (well inside genuine distribution)
#   - 0.45-0.65 = medium confidence (overlap region, needs human review)
#   - <0.45 = low confidence (likely impostor, shown for completeness)
HIGH_THRESHOLD = 0.65
MEDIUM_THRESHOLD = 0.45  # also used as default minimum match threshold


def confidence_band(score: float) -> ConfidenceBand:
    if score >= HIGH_THRESHOLD:
        return "high"
    if score >= MEDIUM_THRESHOLD:
        return "medium"
    return "low"


@dataclass
class RawMatch:
    identity_id: uuid.UUID
    name: str
    source: str
    consent_status: str
    score: float
    image_path: str | None
    image_id: uuid.UUID | None = None
    metadata_: dict | None = None


async def vector_search(
    db: AsyncSession,
    embedding: np.ndarray,
    top_k: int,
    threshold: float,
) -> list[RawMatch]:
    """Query pgvector HNSW index and group results by identity (best score wins)."""
    # Fetch top_k * 5 candidates to ensure we have enough after grouping by identity
    candidates = top_k * 5

    sql = text("""
        SELECT
            i.id          AS identity_id,
            i.name        AS name,
            i.source      AS source,
            i.consent_status AS consent_status,
            i.metadata    AS metadata_,
            img.storage_path AS image_path,
            img.id        AS image_id,
            1 - (fe.embedding <=> CAST(:embedding AS vector)) AS score
        FROM face_embeddings fe
        JOIN identities i ON i.id = fe.identity_id
        LEFT JOIN images img ON img.id = fe.image_id
        WHERE 1 - (fe.embedding <=> CAST(:embedding AS vector)) >= :threshold
        ORDER BY fe.embedding <=> CAST(:embedding AS vector)
        LIMIT :candidates
    """)

    result = await db.execute(
        sql,
        {
            "embedding": str(embedding.tolist()),
            "threshold": threshold,
            "candidates": candidates,
        },
    )
    rows = result.fetchall()

    # Group by identity — keep best score per identity
    best: dict[uuid.UUID, RawMatch] = {}
    for row in rows:
        iid = row.identity_id
        if iid not in best or row.score > best[iid].score:
            best[iid] = RawMatch(
                identity_id=iid,
                name=row.name,
                source=row.source,
                consent_status=row.consent_status,
                score=float(row.score),
                image_path=row.image_path,
                image_id=row.image_id,
                metadata_=row.metadata_,
            )

    # Sort by score descending, take top_k
    ranked = sorted(best.values(), key=lambda m: m.score, reverse=True)[:top_k]
    return ranked


async def save_search(
    db: AsyncSession,
    user_id: uuid.UUID,
    embedding: np.ndarray,
    matches: list[RawMatch],
    top_k: int,
    threshold: float,
    face_index: int,
    case_id: uuid.UUID | None = None,
    query_image_id: uuid.UUID | None = None,
) -> Search:
    """Persist the search and its results to the database."""
    search = Search(
        user_id=user_id,
        case_id=case_id,
        query_image_id=query_image_id,
        top_k=top_k,
        threshold=threshold,
        face_index=face_index,
        status="completed",
    )
    db.add(search)
    await db.flush()

    for rank, match in enumerate(matches, start=1):
        db.add(SearchResult(
            search_id=search.id,
            identity_id=match.identity_id,
            score=match.score,
            rank=rank,
        ))

    await db.commit()
    await db.refresh(search)
    logger.info(
        "search_saved",
        search_id=str(search.id),
        matches=len(matches),
        top_score=matches[0].score if matches else None,
    )
    return search


async def save_query_image(
    db: AsyncSession,
    image_data: bytes,
    user_id: uuid.UUID,
) -> uuid.UUID:
    """Store the query image and return its DB id."""
    from app.db.models import Image
    from app.services.phash import compute_phash
    from datetime import timedelta

    settings = get_settings()
    storage = get_storage()
    filename = f"query_{uuid.uuid4()}.jpg"
    path = await storage.save(image_data, filename)
    phash = compute_phash(image_data)

    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.query_image_retention_days
    )
    img = Image(
        identity_id=None,
        storage_path=path,
        phash=phash,
        is_query=True,
        expires_at=expires_at,
    )
    db.add(img)
    await db.flush()
    img_id = img.id
    await db.commit()
    return img_id

#!/usr/bin/env python
"""Batch-ingest a dataset folder into the face gallery.

Usage:
    python scripts/ingest_dataset.py \\
        --dataset-dir data/gallery/lfw \\
        --source "LFW" \\
        --consent-status dataset_license \\
        [--batch-size 32] \\
        [--resume]

Folder structure expected:
    dataset-dir/
        identity_name/
            image1.jpg
            image2.jpg
        ...

Resume support: a .ingest_progress file is written next to the dataset dir.
Skipped images are logged with reasons to .ingest_skips.jsonl.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
import io
from datetime import datetime, timezone

import numpy as np
from PIL import Image as PILImage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from tqdm import tqdm

from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.db.models import Identity
from app.services.face_engine import FaceEngine, MultipleFacesError, NoFaceError
from app.services.gallery import add_embedding, create_identity, phash_exists
from app.services.image_utils import UploadError, validate_and_decode
from app.services.phash import compute_phash
from app.schemas.gallery import IdentityCreate

setup_logging()
logger = get_logger(__name__)

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def _to_jpeg_bytes(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    PILImage.fromarray(arr).save(buf, format="JPEG", quality=90)
    return buf.getvalue()


async def _get_or_create_identity(
    db: AsyncSession,
    name: str,
    source: str,
    consent_status: str,
) -> Identity:
    result = await db.execute(
        select(Identity).where(Identity.name == name, Identity.source == source)
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing
    return await create_identity(
        db,
        IdentityCreate(name=name, source=source, consent_status=consent_status),  # type: ignore[arg-type]
    )


async def ingest(
    dataset_dir: Path,
    source: str,
    consent_status: str,
    batch_size: int,
    resume: bool,
    min_images: int = 1,
    max_identities: int | None = None,
) -> None:
    settings = get_settings()
    engine_db = create_async_engine(settings.database_url, pool_pre_ping=True)
    SessionLocal = async_sessionmaker(engine_db, expire_on_commit=False)

    # Load face engine once
    logger.info("loading_face_engine")
    face_engine = FaceEngine.get()

    # Resume support: track processed image paths
    progress_file = dataset_dir.parent / f".ingest_progress_{dataset_dir.name}"
    skips_file = dataset_dir.parent / f".ingest_skips_{dataset_dir.name}.jsonl"
    processed: set[str] = set()

    if resume and progress_file.exists():
        processed = set(progress_file.read_text().splitlines())
        logger.info("resume_mode", already_processed=len(processed))

    all_dirs = sorted([d for d in dataset_dir.iterdir() if d.is_dir()])

    # Filter by minimum images per identity
    identity_dirs = [
        d for d in all_dirs
        if sum(1 for f in d.iterdir() if f.suffix.lower() in SUPPORTED_EXTS) >= min_images
    ]

    if max_identities:
        identity_dirs = identity_dirs[:max_identities]

    skipped_identities = len(all_dirs) - len(identity_dirs)
    print(f"📂 {len(identity_dirs)} identities qualify (≥{min_images} images), "
          f"{skipped_identities} skipped")

    all_images = [
        (id_dir, img)
        for id_dir in identity_dirs
        for img in sorted(id_dir.iterdir())
        if img.suffix.lower() in SUPPORTED_EXTS
    ]
    print(f"🖼️  {len(all_images)} images to process "
          f"(~{len(all_images) * 3 / 60:.0f} min estimated on CPU)")

    stats = {"processed": 0, "embedded": 0, "skipped": 0, "identities": 0}

    with (
        tqdm(total=len(all_images), desc="Ingesting", unit="img") as pbar,
        open(skips_file, "a") as skips_fh,
    ):
        # Process in batches per identity to amortize DB round-trips
        for id_dir in identity_dirs:
            images = sorted(
                [f for f in id_dir.iterdir() if f.suffix.lower() in SUPPORTED_EXTS]
            )
            if not images:
                continue

            async with SessionLocal() as db:
                identity = await _get_or_create_identity(
                    db, id_dir.name, source, consent_status
                )
                identity_id = identity.id
                is_new = identity.created_at.replace(tzinfo=timezone.utc) > \
                    datetime.now(timezone.utc).replace(microsecond=0)

            if is_new:
                stats["identities"] += 1

            # Batch images for this identity
            for i in range(0, len(images), batch_size):
                batch = images[i : i + batch_size]
                for img_path in batch:
                    pbar.update(1)
                    rel = str(img_path)

                    if rel in processed:
                        stats["skipped"] += 1
                        pbar.set_postfix(stats)
                        continue

                    stats["processed"] += 1

                    try:
                        raw = img_path.read_bytes()
                        phash = compute_phash(raw)

                        async with SessionLocal() as db:
                            if await phash_exists(db, phash, identity_id):
                                _log_skip(skips_fh, rel, "duplicate_phash")
                                stats["skipped"] += 1
                                pbar.set_postfix(stats)
                                _mark_processed(progress_file, rel)
                                processed.add(rel)
                                continue

                        arr = validate_and_decode(raw)
                        embedding = face_engine.embed_one(arr)

                        async with SessionLocal() as db:
                            await add_embedding(
                                db,
                                identity_id=identity_id,
                                embedding=embedding,
                                image_data=_to_jpeg_bytes(arr),
                                quality_score=None,
                                phash=phash,
                            )

                        stats["embedded"] += 1
                        _mark_processed(progress_file, rel)
                        processed.add(rel)

                    except UploadError as exc:
                        _log_skip(skips_fh, rel, f"upload_error: {exc}")
                        stats["skipped"] += 1
                    except NoFaceError as exc:
                        _log_skip(skips_fh, rel, f"no_face: {exc}")
                        stats["skipped"] += 1
                    except MultipleFacesError as exc:
                        _log_skip(skips_fh, rel, f"multiple_faces: {exc}")
                        stats["skipped"] += 1
                        _mark_processed(progress_file, rel)
                        processed.add(rel)
                    except Exception as exc:
                        _log_skip(skips_fh, rel, f"error: {exc}")
                        stats["skipped"] += 1

                    pbar.set_postfix(stats)

    await engine_db.dispose()
    logger.info("ingest_complete", **stats)
    print(f"\n✅ Done — embedded: {stats['embedded']}, skipped: {stats['skipped']}")
    print(f"   Skips logged to: {skips_file}")


def _log_skip(fh: object, path: str, reason: str) -> None:
    import json as _json
    print(
        _json.dumps({"path": path, "reason": reason, "ts": datetime.now(timezone.utc).isoformat()}),
        file=fh,  # type: ignore[arg-type]
    )


def _mark_processed(progress_file: Path, rel: str) -> None:
    with open(progress_file, "a") as f:
        f.write(rel + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a face dataset into the gallery.")
    parser.add_argument("--dataset-dir", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument(
        "--consent-status",
        required=True,
        choices=["public_figure", "dataset_license", "explicit_consent"],
    )
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--resume", action="store_true", help="Skip already-processed images")
    parser.add_argument(
        "--min-images", type=int, default=1,
        help="Skip identities with fewer than this many images (default: 1)"
    )
    parser.add_argument(
        "--max-identities", type=int, default=None,
        help="Cap the number of identities to ingest (useful for quick tests)"
    )
    args = parser.parse_args()

    if not args.dataset_dir.exists():
        print(f"❌ Dataset dir not found: {args.dataset_dir}")
        sys.exit(1)

    asyncio.run(
        ingest(
            dataset_dir=args.dataset_dir,
            source=args.source,
            consent_status=args.consent_status,
            batch_size=args.batch_size,
            resume=args.resume,
            min_images=args.min_images,
            max_identities=args.max_identities,
        )
    )


if __name__ == "__main__":
    main()

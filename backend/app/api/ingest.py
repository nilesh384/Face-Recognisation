"""Ingest router: bulk image upload with SSE progress streaming.

Flow:
  1. POST /gallery/ingest          — upload files + metadata, returns job_id immediately
  2. GET  /gallery/ingest/{job_id} — SSE stream; emits progress events until done
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.db.session import AsyncSessionLocal, get_db
from app.schemas.gallery import (
    ConsentStatus,
    IdentityCreate,
    IdentityUpdate,
    PersonDetails,
)
from app.services import gallery as gallery_svc
from app.services.auth import get_current_user
from app.services.dependencies import get_face_engine
from app.services.face_engine import (
    FaceEngine,
    MultipleFacesError,
    NoFaceError,
    get_inference_semaphore,
)
from app.services.image_utils import UploadError, validate_and_decode
from app.services.ingest import (
    FileResult,
    IngestJob,
    JobStatus,
    cleanup_job,
    create_job,
    get_job,
)
from app.services.phash import compute_phash

router = APIRouter(prefix="/gallery", tags=["gallery"])

_ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}


# ---------------------------------------------------------------------------
# POST /gallery/ingest  — start job
# ---------------------------------------------------------------------------

@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def start_ingest(
    files: list[UploadFile] = File(..., description="Images to ingest"),
    name: str = Form(..., description="Identity name, or 'auto' to derive from filename"),
    source: str = Form("upload"),
    consent_status: ConsentStatus = Form("explicit_consent"),
    # details as JSON string — e.g. '{"dob": "1990-01-01", "nationality": "US"}'
    details: str | None = Form(None, description="PersonDetails as JSON string"),
    identity_id: uuid.UUID | None = Form(None),
    db: AsyncSession = Depends(get_db),
    engine: FaceEngine = Depends(get_face_engine),
    current_user: User = Depends(get_current_user),
) -> dict:
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    # Parse details JSON if provided
    parsed_details: PersonDetails | None = None
    if details:
        try:
            import json as _json
            parsed_details = PersonDetails.model_validate(_json.loads(details))
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid details JSON: {e}")

    file_payloads: list[tuple[str, bytes]] = []
    for f in files:
        data = await f.read()
        file_payloads.append((f.filename or "unknown", data))

    if identity_id is not None:
        identity = await gallery_svc.get_identity(db, identity_id)
        if identity is None:
            raise HTTPException(status_code=404, detail="Identity not found.")
        if parsed_details is not None:
            identity = await gallery_svc.update_identity(
                db, identity, IdentityUpdate(details=parsed_details)
            )
    else:
        effective_name = name if name != "auto" else _derive_name(file_payloads[0][0])
        identity = await gallery_svc.create_identity(
            db,
            IdentityCreate(
                name=effective_name,
                source=source,
                consent_status=consent_status,
                details=parsed_details,
            ),
        )

    job = create_job(str(identity.id), identity.name, len(file_payloads))

    # Launch background processing — uses its own DB session
    asyncio.create_task(
        _process_job(job, file_payloads, str(identity.id), engine)
    )

    return {
        "job_id": job.id,
        "identity_id": str(identity.id),
        "identity_name": identity.name,
        "total_files": len(file_payloads),
        "stream_url": f"/gallery/ingest/{job.id}/stream",
    }


# ---------------------------------------------------------------------------
# GET /gallery/ingest/{job_id}/stream  — SSE progress
# ---------------------------------------------------------------------------

@router.get("/ingest/{job_id}/stream")
async def ingest_stream(
    job_id: str,
    _: User = Depends(get_current_user),
) -> StreamingResponse:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")

    return StreamingResponse(
        _sse_generator(job),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# GET /gallery/ingest/{job_id}  — poll status (non-SSE fallback)
# ---------------------------------------------------------------------------

@router.get("/ingest/{job_id}")
async def get_ingest_status(
    job_id: str,
    _: User = Depends(get_current_user),
) -> dict:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return _job_summary(job)


# ---------------------------------------------------------------------------
# Background processing
# ---------------------------------------------------------------------------

async def _process_job(
    job: IngestJob,
    file_payloads: list[tuple[str, bytes]],
    identity_id: str,
    engine: FaceEngine,
) -> None:
    job.status = JobStatus.running
    job.push({"type": "start", **_job_summary(job)})

    sem = get_inference_semaphore()
    loop = asyncio.get_event_loop()

    async with AsyncSessionLocal() as db:
        for filename, data in file_payloads:
            result = await _process_one(
                db, engine, sem, loop,
                identity_id=uuid.UUID(identity_id),
                filename=filename,
                data=data,
            )
            job.results.append(result)
            job.processed += 1
            if result.status == "ok":
                job.succeeded += 1
            elif result.status == "skipped":
                job.skipped += 1
            else:
                job.failed += 1

            job.push({
                "type": "progress",
                "filename": filename,
                "file_status": result.status,
                "reason": result.reason,
                "embedding_id": result.embedding_id,
                **_job_summary(job),
            })

    job.status = JobStatus.done
    job.push({"type": "done", **_job_summary(job)})


async def _process_one(
    db: AsyncSession,
    engine: FaceEngine,
    sem: asyncio.Semaphore,
    loop: asyncio.AbstractEventLoop,
    identity_id: uuid.UUID,
    filename: str,
    data: bytes,
) -> FileResult:
    try:
        image = validate_and_decode(data)
    except UploadError as e:
        return FileResult(filename=filename, status="error", reason=str(e))

    phash = compute_phash(data)
    if await gallery_svc.phash_exists(db, phash, identity_id):
        return FileResult(filename=filename, status="skipped", reason="duplicate")

    try:
        async with sem:
            embedding = await loop.run_in_executor(None, engine.embed_one, image)
    except NoFaceError as e:
        return FileResult(filename=filename, status="error", reason=str(e))
    except MultipleFacesError as e:
        return FileResult(filename=filename, status="error", reason=str(e))

    emb = await gallery_svc.add_embedding(
        db,
        identity_id=identity_id,
        embedding=embedding,
        image_data=data,
        quality_score=None,
        phash=phash,
    )
    return FileResult(filename=filename, status="ok", embedding_id=str(emb.id))


# ---------------------------------------------------------------------------
# SSE generator
# ---------------------------------------------------------------------------

async def _sse_generator(job: IngestJob):
    while True:
        event = await asyncio.wait_for(job.next_event(), timeout=60.0)
        yield f"data: {json.dumps(event)}\n\n"
        if event.get("type") in ("done", "failed"):
            break


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _job_summary(job: IngestJob) -> dict:
    return {
        "job_id": job.id,
        "identity_id": job.identity_id,
        "identity_name": job.identity_name,
        "status": job.status.value,
        "total": job.total,
        "processed": job.processed,
        "succeeded": job.succeeded,
        "skipped": job.skipped,
        "failed": job.failed,
        "percent": round(job.processed / job.total * 100) if job.total else 0,
    }


def _derive_name(filename: str) -> str:
    """Derive identity name from filename: 'John_Doe_001.jpg' -> 'John Doe'."""
    stem = filename.rsplit(".", 1)[0]
    # Strip trailing numbers/underscores
    parts = stem.replace("-", "_").split("_")
    name_parts = [p for p in parts if not p.isdigit()]
    return " ".join(name_parts).title() or stem

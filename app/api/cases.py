"""Cases router: CRUD, notes, search attachment, result tagging, PDF export, clustering."""
from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, Identity, Search, SearchResult, User
from app.db.session import get_db
from app.schemas.cases import (
    CaseCreate, CaseListResponse, CaseResponse, CaseUpdate,
    ClusterRequest, ClusterResponse, ClusterGroup,
    NoteCreate, NoteResponse, TagResultRequest,
)
from app.services import cases as cases_svc
from app.services.auth import get_current_user
from app.services.clustering import cluster_faces, summarise_clusters
from app.services.dependencies import get_face_engine
from app.services.exif import extract_exif
from app.services.face_engine import FaceEngine, NoFaceError
from app.services.image_utils import UploadError, validate_and_decode
from app.services.reports import generate_case_report

router = APIRouter(prefix="/cases", tags=["cases"])

# Placeholder until Phase 7 auth
_ANON_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def _case_response(case) -> CaseResponse:  # type: ignore[no-untyped-def]
    return CaseResponse(
        id=case.id,
        title=case.title,
        description=case.description,
        status=case.status,
        owner_id=case.owner_id,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


# ---------------------------------------------------------------------------
# Case CRUD
# ---------------------------------------------------------------------------

@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case(
    data: CaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseResponse:
    case = await cases_svc.create_case(db, data, current_user.id)
    return _case_response(case)


@router.get("", response_model=CaseListResponse)
async def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseListResponse:
    cases, total = await cases_svc.list_cases(db, current_user.id, page, page_size)
    return CaseListResponse(
        items=[_case_response(c) for c in cases],
        total=total, page=page, page_size=page_size,
    )


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> CaseResponse:
    case = await cases_svc.get_case(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    return _case_response(case)


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(
    case_id: uuid.UUID,
    data: CaseUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> CaseResponse:
    case = await cases_svc.get_case(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    case = await cases_svc.update_case(db, case, data)
    return _case_response(case)


# ---------------------------------------------------------------------------
# Searches
# ---------------------------------------------------------------------------

@router.post("/{case_id}/searches/{search_id}", response_model=dict)
async def attach_search(
    case_id: uuid.UUID,
    search_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    case = await cases_svc.get_case(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    ok = await cases_svc.attach_search(db, case_id, search_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Search not found.")
    return {"attached": True, "case_id": str(case_id), "search_id": str(search_id)}


@router.get("/{case_id}/searches", response_model=list[dict])
async def list_case_searches(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict]:
    case = await cases_svc.get_case(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    searches = await cases_svc.list_searches_for_case(db, case_id)
    return [
        {"search_id": str(s.id), "created_at": s.created_at.isoformat(),
         "threshold": s.threshold, "status": s.status}
        for s in searches
    ]


# ---------------------------------------------------------------------------
# Result tagging
# ---------------------------------------------------------------------------

@router.patch("/results/{result_id}/tag", response_model=dict)
async def tag_result(
    result_id: uuid.UUID,
    data: TagResultRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict:
    sr = await cases_svc.tag_result(db, result_id, data.tag, data.reason)
    if sr is None:
        raise HTTPException(status_code=404, detail="Search result not found.")
    return {"result_id": str(result_id), "tag": sr.tag, "reason": sr.tag_reason}


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

@router.post("/{case_id}/notes", response_model=NoteResponse, status_code=201)
async def add_note(
    case_id: uuid.UUID,
    data: NoteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NoteResponse:
    case = await cases_svc.get_case(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    note = await cases_svc.add_note(db, case_id, current_user.id, data.content)
    return NoteResponse(
        id=note.id, case_id=note.case_id, author_id=note.author_id,
        content=note.content, created_at=note.created_at,
    )


@router.get("/{case_id}/notes", response_model=list[NoteResponse])
async def list_notes(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[NoteResponse]:
    case = await cases_svc.get_case(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    notes = await cases_svc.list_notes(db, case_id)
    return [
        NoteResponse(
            id=n.id, case_id=n.case_id, author_id=n.author_id,
            content=n.content, created_at=n.created_at,
        )
        for n in notes
    ]


# ---------------------------------------------------------------------------
# EXIF extraction
# ---------------------------------------------------------------------------

@router.post("/exif", response_model=dict)
async def extract_exif_endpoint(
    file: UploadFile = File(...),
    _: User = Depends(get_current_user),
) -> dict:
    """Extract EXIF metadata from an uploaded image."""
    data = await file.read()
    return extract_exif(data)


# ---------------------------------------------------------------------------
# Clustering
# ---------------------------------------------------------------------------

@router.post("/cluster", response_model=ClusterResponse)
async def cluster_images(
    files: list[UploadFile] = File(...),
    threshold: float = Query(0.55, ge=0.0, le=1.0),
    engine: FaceEngine = Depends(get_face_engine),
    _: User = Depends(get_current_user),
) -> ClusterResponse:
    """Upload multiple images and group faces that likely belong to the same person."""
    all_embeddings: list[tuple[int, int, object]] = []

    for img_idx, file in enumerate(files):
        data = await file.read()
        try:
            image = validate_and_decode(data)
        except UploadError:
            continue
        try:
            loop = asyncio.get_event_loop()
            embs = await loop.run_in_executor(None, engine.embed, image)
            for face_idx, emb in enumerate(embs):
                all_embeddings.append((img_idx, face_idx, emb))
        except NoFaceError:
            continue

    if not all_embeddings:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No faces detected in any of the uploaded images.",
        )

    results = cluster_faces(all_embeddings, threshold=threshold)  # type: ignore[arg-type]
    groups = summarise_clusters(results)

    return ClusterResponse(
        groups=[
            ClusterGroup(
                cluster_id=cid,
                face_count=len(members),
                representative_image_index=members[0].image_index,
            )
            for cid, members in sorted(groups.items())
        ],
        total_faces=len(results),
        total_clusters=len(groups),
    )


# ---------------------------------------------------------------------------
# PDF report
# ---------------------------------------------------------------------------

@router.get("/{case_id}/report.pdf")
async def export_pdf(
    case_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Response:
    """Export a case as a PDF report."""
    case = await cases_svc.get_case(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")

    # Fetch owner email
    from app.db.models import User
    user_result = await db.execute(select(User).where(User.id == case.owner_id))
    user = user_result.scalar_one_or_none()
    owner_email = user.email if user else "unknown"

    # Fetch searches + results
    searches_data = []
    searches = await cases_svc.list_searches_for_case(db, case_id)
    for s in searches:
        results_q = await db.execute(
            select(SearchResult, Identity)
            .join(Identity, Identity.id == SearchResult.identity_id)
            .where(SearchResult.search_id == s.id)
            .order_by(SearchResult.rank)
        )
        results_rows = results_q.all()
        searches_data.append({
            "search_id": str(s.id),
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M UTC"),
            "threshold": s.threshold,
            "results": [
                {
                    "rank": sr.rank,
                    "name": identity.name,
                    "score": sr.score,
                    "confidence": "high" if sr.score >= 0.65 else "medium" if sr.score >= 0.45 else "low",
                    "tag": sr.tag,
                }
                for sr, identity in results_rows
            ],
        })

    # Fetch notes
    notes = await cases_svc.list_notes(db, case_id)
    notes_data = [
        {"author": owner_email, "content": n.content,
         "created_at": n.created_at.strftime("%Y-%m-%d %H:%M UTC")}
        for n in notes
    ]

    # Fetch audit entries for this case
    audit_result = await db.execute(
        select(AuditLog)
        .where(AuditLog.resource_id == str(case_id))
        .order_by(AuditLog.created_at)
        .limit(50)
    )
    audit_data = [
        {
            "created_at": a.created_at.strftime("%Y-%m-%d %H:%M"),
            "user": str(a.user_id or "system"),
            "action": a.action,
            "detail": str(a.detail or ""),
        }
        for a in audit_result.scalars().all()
    ]

    pdf_bytes = generate_case_report(
        case_id=case_id,
        case_title=case.title,
        case_description=case.description,
        case_status=case.status,
        owner_email=owner_email,
        searches=searches_data,
        notes=notes_data,
        audit_entries=audit_data,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=case_{case_id}.pdf"},
    )

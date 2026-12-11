"""Cases service: CRUD for cases, notes, and search result tagging."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import Case, CaseNote, Search, SearchResult
from app.schemas.cases import CaseCreate, CaseUpdate

logger = get_logger(__name__)


async def create_case(db: AsyncSession, data: CaseCreate, owner_id: uuid.UUID) -> Case:
    case = Case(owner_id=owner_id, title=data.title, description=data.description)
    db.add(case)
    await db.commit()
    await db.refresh(case)
    logger.info("case_created", case_id=str(case.id), title=case.title)
    return case


async def get_case(db: AsyncSession, case_id: uuid.UUID) -> Case | None:
    result = await db.execute(select(Case).where(Case.id == case_id))
    return result.scalar_one_or_none()


async def list_cases(
    db: AsyncSession, owner_id: uuid.UUID, page: int = 1, page_size: int = 20
) -> tuple[list[Case], int]:
    offset = (page - 1) * page_size
    total = (await db.execute(
        select(func.count()).select_from(Case).where(Case.owner_id == owner_id)
    )).scalar_one()
    cases = (await db.execute(
        select(Case).where(Case.owner_id == owner_id)
        .order_by(Case.created_at.desc()).offset(offset).limit(page_size)
    )).scalars().all()
    return list(cases), total


async def update_case(db: AsyncSession, case: Case, data: CaseUpdate) -> Case:
    if data.title is not None:
        case.title = data.title
    if data.description is not None:
        case.description = data.description
    if data.status is not None:
        case.status = data.status
    await db.commit()
    await db.refresh(case)
    return case


async def attach_search(db: AsyncSession, case_id: uuid.UUID, search_id: uuid.UUID) -> bool:
    result = await db.execute(select(Search).where(Search.id == search_id))
    search = result.scalar_one_or_none()
    if search is None:
        return False
    search.case_id = case_id
    await db.commit()
    return True


async def add_note(
    db: AsyncSession, case_id: uuid.UUID, author_id: uuid.UUID, content: str
) -> CaseNote:
    note = CaseNote(case_id=case_id, author_id=author_id, content=content)
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return note


async def list_notes(db: AsyncSession, case_id: uuid.UUID) -> list[CaseNote]:
    result = await db.execute(
        select(CaseNote).where(CaseNote.case_id == case_id).order_by(CaseNote.created_at)
    )
    return list(result.scalars().all())


async def tag_result(
    db: AsyncSession, result_id: uuid.UUID, tag: str, reason: str | None
) -> SearchResult | None:
    result = await db.execute(select(SearchResult).where(SearchResult.id == result_id))
    sr = result.scalar_one_or_none()
    if sr is None:
        return None
    sr.tag = tag
    sr.tag_reason = reason
    await db.commit()
    await db.refresh(sr)
    return sr


async def list_searches_for_case(db: AsyncSession, case_id: uuid.UUID) -> list[Search]:
    result = await db.execute(
        select(Search).where(Search.case_id == case_id).order_by(Search.created_at.desc())
    )
    return list(result.scalars().all())

"""In-memory ingest job store for SSE progress tracking."""
from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class JobStatus(str, Enum):
    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"


@dataclass
class FileResult:
    filename: str
    status: Literal["ok", "skipped", "error"]
    reason: str = ""
    embedding_id: str = ""


@dataclass
class IngestJob:
    id: str
    identity_id: str
    identity_name: str
    total: int
    processed: int = 0
    succeeded: int = 0
    skipped: int = 0
    failed: int = 0
    status: JobStatus = JobStatus.pending
    results: list[FileResult] = field(default_factory=list)
    # Queue for SSE events — each item is a dict
    _queue: asyncio.Queue = field(default_factory=asyncio.Queue, repr=False)

    def push(self, event: dict) -> None:
        self._queue.put_nowait(event)

    async def next_event(self) -> dict | None:
        return await self._queue.get()


# Global job store: job_id -> IngestJob
_jobs: dict[str, IngestJob] = {}


def create_job(identity_id: str, identity_name: str, total: int) -> IngestJob:
    job_id = str(uuid.uuid4())
    job = IngestJob(id=job_id, identity_id=identity_id, identity_name=identity_name, total=total)
    _jobs[job_id] = job
    return job


def get_job(job_id: str) -> IngestJob | None:
    return _jobs.get(job_id)


def cleanup_job(job_id: str) -> None:
    _jobs.pop(job_id, None)

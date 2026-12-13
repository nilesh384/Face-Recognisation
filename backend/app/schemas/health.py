from datetime import datetime
from typing import Any

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    db: str
    timestamp: datetime
    pool: dict[str, Any] = {}

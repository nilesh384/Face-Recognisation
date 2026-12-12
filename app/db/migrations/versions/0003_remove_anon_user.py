"""remove anon placeholder user

Revision ID: 0003
Revises: 0002
Create Date: 2024-01-03 00:00:00.000000
"""
from __future__ import annotations

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_ANON_ID = "00000000-0000-0000-0000-000000000001"


def upgrade() -> None:
    op.execute(f"DELETE FROM users WHERE id = '{_ANON_ID}'")


def downgrade() -> None:
    pass  # no restore — anon user should not exist in production

"""add performance indexes

Revision ID: 0002
Revises: 0001
Create Date: 2024-01-02 00:00:00.000000
"""
from __future__ import annotations

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_searches_user_id", "searches", ["user_id"])
    op.create_index("ix_searches_case_id", "searches", ["case_id"])
    op.create_index("ix_search_results_search_id", "search_results", ["search_id"])
    op.create_index("ix_case_notes_case_id", "case_notes", ["case_id"])


def downgrade() -> None:
    op.drop_index("ix_case_notes_case_id", table_name="case_notes")
    op.drop_index("ix_search_results_search_id", table_name="search_results")
    op.drop_index("ix_searches_case_id", table_name="searches")
    op.drop_index("ix_searches_user_id", table_name="searches")

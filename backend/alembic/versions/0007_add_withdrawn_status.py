"""add withdrawn to application_status enum

Revision ID: 0007_add_withdrawn_status
Revises: 0006_retry_uniqueness
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0007_add_withdrawn_status"
down_revision = "0006_retry_uniqueness"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            op.execute("ALTER TYPE application_status ADD VALUE IF NOT EXISTS 'withdrawn'")


def downgrade() -> None:
    bind = op.get_bind()
    status_expression = "status::text" if bind.dialect.name == "postgresql" else "status"
    withdrawn_count = bind.execute(
        sa.text(
            f"SELECT count(*) FROM applications WHERE {status_expression} = 'withdrawn'"
        )
    ).scalar_one()
    if withdrawn_count:
        raise RuntimeError(
            "Cannot downgrade application status progression while applications use "
            "'withdrawn' status. Update or remove those applications first."
        )
    # PostgreSQL does not support removing enum values via ALTER TYPE; unused values remain.

"""add withdrawn to application_status enum

Revision ID: 0007_add_withdrawn_status
Revises: 0006_retry_uniqueness
"""
import sqlalchemy as sa
from alembic import op

revision = "0007_add_withdrawn_status"
down_revision = "0006_retry_uniqueness"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TYPE application_status ADD VALUE IF NOT EXISTS 'withdrawn'")


def downgrade() -> None:
    pass

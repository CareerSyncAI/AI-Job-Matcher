"""enforce database-level retry uniqueness on resume_analysis_runs

Revision ID: 0006_retry_uniqueness
Revises: 0005_harden_analysis_runs
"""
import sqlalchemy as sa

from alembic import op

revision = "0006_retry_uniqueness"
down_revision = "0005_harden_analysis_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_resume_analysis_runs_retry_of_run_id",
        "resume_analysis_runs",
        ["retry_of_run_id"],
        unique=True,
        postgresql_where=sa.text("retry_of_run_id IS NOT NULL"),
        sqlite_where=sa.text("retry_of_run_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_resume_analysis_runs_retry_of_run_id", table_name="resume_analysis_runs")

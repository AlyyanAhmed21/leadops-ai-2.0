"""phase 2 qualification jobs

Revision ID: ae21c7d44a10
Revises: 758b918ebccd
Create Date: 2026-10-15
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision: str = "ae21c7d44a10"
down_revision: Union[str, Sequence[str], None] = "758b918ebccd"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table("qualification_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("result_id", sa.Uuid(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["result_id"], ["qualification_results.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lead_id", "request_id", name="uq_qualification_job_request"))
    op.create_index("ix_qualification_jobs_status_created", "qualification_jobs", ["status", "created_at"])

def downgrade() -> None:
    op.drop_index("ix_qualification_jobs_status_created", table_name="qualification_jobs")
    op.drop_table("qualification_jobs")
    op.drop_column("leads", "qualification_notes")

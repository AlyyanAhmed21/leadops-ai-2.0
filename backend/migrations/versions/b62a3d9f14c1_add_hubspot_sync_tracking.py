"""Add HubSpot sync tracking.

Revision ID: b62a3d9f14c1
Revises: 878b58670a1d
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b62a3d9f14c1"
down_revision: Union[str, Sequence[str], None] = "878b58670a1d"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "hubspot_syncs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Uuid(), nullable=False),
        sa.Column("hubspot_contact_id", sa.String(length=100), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lead_id", name="uq_hubspot_sync_lead"),
        sa.UniqueConstraint("hubspot_contact_id"),
    )
    op.create_index("ix_hubspot_sync_status", "hubspot_syncs", ["status"])

def downgrade() -> None:
    op.drop_index("ix_hubspot_sync_status", table_name="hubspot_syncs")
    op.drop_table("hubspot_syncs")

"""Add configurable workspace ICP profile."""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c48f02d3a671"
down_revision: str | Sequence[str] | None = "b62a3d9f14c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "icp_profiles",
        sa.Column("key", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("criteria", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("icp_profiles")

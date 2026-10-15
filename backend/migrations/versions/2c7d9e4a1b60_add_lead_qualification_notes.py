"""add persistent qualification notes to leads

Revision ID: 2c7d9e4a1b60
Revises: 758b918ebccd
Create Date: 2026-10-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "2c7d9e4a1b60"
down_revision: Union[str, Sequence[str], None] = "758b918ebccd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "leads",
        sa.Column("qualification_notes", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("leads", "qualification_notes")

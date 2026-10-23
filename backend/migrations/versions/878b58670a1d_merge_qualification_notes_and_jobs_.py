"""merge qualification notes and jobs migrations

Revision ID: 878b58670a1d
Revises: 2c7d9e4a1b60, ae21c7d44a10
Create Date: 2026-10-15 16:12:43.117989

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '878b58670a1d'
down_revision: Union[str, Sequence[str], None] = ('2c7d9e4a1b60', 'ae21c7d44a10')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass

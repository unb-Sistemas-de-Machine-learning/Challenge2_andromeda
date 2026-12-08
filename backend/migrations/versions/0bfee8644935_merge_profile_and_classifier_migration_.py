"""merge profile and classifier migration branches

Revision ID: 0bfee8644935
Revises: d8f2a4c6e8b0, e6f7a8b9c0d1
Create Date: 2026-12-07 23:55:21.720680

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0bfee8644935'
down_revision: Union[str, Sequence[str], None] = ('d8f2a4c6e8b0', 'e6f7a8b9c0d1')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass

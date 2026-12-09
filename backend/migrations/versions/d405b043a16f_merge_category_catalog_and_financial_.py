"""merge category catalog and financial alerts

Revision ID: d405b043a16f
Revises: c4d6e8f0a1b3, 1a2b3c4d5e6f
Create Date: 2026-12-08 23:22:07.850535

"""
from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = 'd405b043a16f'
down_revision: Union[str, Sequence[str], None] = ('c4d6e8f0a1b3', '1a2b3c4d5e6f')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass

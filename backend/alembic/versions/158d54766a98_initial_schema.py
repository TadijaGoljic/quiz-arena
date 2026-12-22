'''initial_schema

Revision ID: 158d54766a98
Revises: 
Create Date: 2026-12-13 16:56:33.394674

'''
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '158d54766a98'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    '''Upgrade schema.'''
    pass


def downgrade() -> None:
    '''Downgrade schema.'''
    pass

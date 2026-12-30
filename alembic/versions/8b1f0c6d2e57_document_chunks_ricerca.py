"""document chunks ricerca

Revision ID: 8b1f0c6d2e57
Revises: 67954c44789d
Create Date: 2026-12-30 18:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '8b1f0c6d2e57'
down_revision: Union[str, Sequence[str], None] = '67954c44789d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'document_chunks',
        sa.Column(
            'ricerca',
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('simple'::regconfig, content)", persisted=True),
            nullable=False,
        ),
    )
    op.create_index('ix_document_chunks_ricerca', 'document_chunks', ['ricerca'], unique=False, postgresql_using='gin')


def downgrade() -> None:
    op.drop_index('ix_document_chunks_ricerca', table_name='document_chunks', postgresql_using='gin')
    op.drop_column('document_chunks', 'ricerca')

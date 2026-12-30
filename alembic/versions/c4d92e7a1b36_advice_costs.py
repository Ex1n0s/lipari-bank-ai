"""advice costs

Revision ID: c4d92e7a1b36
Revises: 8b1f0c6d2e57
Create Date: 2026-12-30 19:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c4d92e7a1b36'
down_revision: Union[str, Sequence[str], None] = '8b1f0c6d2e57'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('advice_costs',
    sa.Column('id', sa.String(), nullable=False),
    sa.Column('tokens', sa.Integer(), nullable=False),
    sa.Column('cost_eur', sa.Numeric(precision=12, scale=6), nullable=False),
    sa.Column('model_used', sa.String(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_advice_costs_created_at'), 'advice_costs', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_advice_costs_created_at'), table_name='advice_costs')
    op.drop_table('advice_costs')

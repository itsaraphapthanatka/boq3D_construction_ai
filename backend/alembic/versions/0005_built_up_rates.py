"""built-up rate components (labor / material / equipment) on rate_card_item

Revision ID: 0005
Revises: 0004
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("labor", "material", "equipment")


def upgrade() -> None:
    # Optional cost breakdown; existing flat rates backfill to 0 (rate stays the total).
    for col in _COLUMNS:
        op.add_column(
            "rate_card_item",
            sa.Column(col, sa.Numeric(18, 4), nullable=False, server_default="0"),
        )


def downgrade() -> None:
    for col in reversed(_COLUMNS):
        op.drop_column("rate_card_item", col)

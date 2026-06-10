"""built-up rate split (labor / material / equipment) snapshotted onto boq_item

Revision ID: 0006
Revises: 0005
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("labor_rate", "material_rate", "equipment_rate")


def upgrade() -> None:
    # Per-unit component rates snapshotted when a built-up rate card is applied. NULL = the line was
    # priced with a flat rate (its amount is "unallocated" in the L/M/E roll-up). Nullable, no default.
    for col in _COLUMNS:
        op.add_column("boq_item", sa.Column(col, sa.Numeric(18, 4), nullable=True))


def downgrade() -> None:
    for col in reversed(_COLUMNS):
        op.drop_column("boq_item", col)

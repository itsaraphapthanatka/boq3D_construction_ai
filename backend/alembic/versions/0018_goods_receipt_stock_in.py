"""procurement→inventory: goods-receipt auto stock-in fields (Milestone 5.3)

Adds optional item_id / quantity / warehouse_id to goods_receipt. When all three are set, recording
the GRN auto-posts a `receipt` stock move (see [[ADR-020-Inventory-Model]]). No DB FK — app-validated,
consistent with cost_control.boq_id.

Revision ID: 0018
Revises: 0017
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("goods_receipt", sa.Column("item_id", sa.Uuid(as_uuid=True), nullable=True))
    op.add_column(
        "goods_receipt", sa.Column("quantity", sa.Numeric(18, 6, asdecimal=False), nullable=True)
    )
    op.add_column(
        "goods_receipt", sa.Column("warehouse_id", sa.Uuid(as_uuid=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("goods_receipt", "warehouse_id")
    op.drop_column("goods_receipt", "quantity")
    op.drop_column("goods_receipt", "item_id")

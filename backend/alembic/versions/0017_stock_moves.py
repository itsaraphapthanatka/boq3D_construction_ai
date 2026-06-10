"""inventory: stock-move ledger (Milestone 5.2)

Revision ID: 0017
Revises: 0016
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

stock_move_kind = sa.Enum(
    "receipt",
    "issue",
    "adjustment",
    "transfer_in",
    "transfer_out",
    name="stock_move_kind",
)


def _audit() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "stock_move",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column(
            "item_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("inventory_item.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "warehouse_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("warehouse.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", stock_move_kind, nullable=False),
        sa.Column("quantity", sa.Numeric(18, 6, asdecimal=False), nullable=False),
        sa.Column("unit_cost", sa.Numeric(18, 4, asdecimal=False), nullable=True),
        sa.Column("occurred_on", sa.Date(), nullable=True),
        sa.Column("reference", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("note", sa.String(length=1000), nullable=False, server_default=""),
        *_audit(),
    )
    op.create_index("ix_stock_move_seq", "stock_move", ["seq"])
    op.create_index("ix_stock_move_item_id", "stock_move", ["item_id"])
    op.create_index("ix_stock_move_warehouse_id", "stock_move", ["warehouse_id"])


def downgrade() -> None:
    op.drop_index("ix_stock_move_warehouse_id", table_name="stock_move")
    op.drop_index("ix_stock_move_item_id", table_name="stock_move")
    op.drop_index("ix_stock_move_seq", table_name="stock_move")
    op.drop_table("stock_move")
    stock_move_kind.drop(op.get_bind(), checkfirst=True)

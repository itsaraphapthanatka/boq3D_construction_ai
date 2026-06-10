"""procurement: supplier quotes against RFQs + their lines (Milestone 4.3)

Revision ID: 0013
Revises: 0012
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

quote_status = sa.Enum("received", "awarded", "rejected", name="quote_status")


def upgrade() -> None:
    op.create_table(
        "quote",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "rfq_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("rfq.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "supplier_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("supplier.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", quote_status, nullable=False, server_default="received"),
        sa.Column("row_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
    )
    op.create_index("ix_quote_rfq_id", "quote", ["rfq_id"])
    op.create_index("ix_quote_supplier_id", "quote", ["supplier_id"])

    op.create_table(
        "quote_line",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "quote_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("quote.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "rfq_line_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("rfq_line.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rate", sa.Numeric(18, 4), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_quote_line_quote_id", "quote_line", ["quote_id"])


def downgrade() -> None:
    op.drop_index("ix_quote_line_quote_id", table_name="quote_line")
    op.drop_table("quote_line")
    op.drop_index("ix_quote_supplier_id", table_name="quote")
    op.drop_index("ix_quote_rfq_id", table_name="quote")
    op.drop_table("quote")
    quote_status.drop(op.get_bind(), checkfirst=True)

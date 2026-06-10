"""AP payments: supplier_payment (net payment + retention release) — ADR-027 / M5 ERP

Records cash paid against an approved supplier invoice. A ``payment`` covers the net payable; a
``retention_release`` pays the retained guarantee later. ``paid_total`` / ``outstanding`` are derived
by summing payments — no denormalized balance.

Revision ID: 0022
Revises: 0021
Create Date: 2026-06-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

supplier_payment_kind = sa.Enum("payment", "retention_release", name="supplier_payment_kind")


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
        "supplier_payment",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "supplier_invoice_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("supplier_invoice.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", supplier_payment_kind, nullable=False),
        sa.Column("amount", sa.Numeric(18, 4, asdecimal=False), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=True),
        sa.Column("note", sa.String(length=1000), nullable=False, server_default=""),
        *_audit(),
    )
    op.create_index(
        "ix_supplier_payment_supplier_invoice_id", "supplier_payment", ["supplier_invoice_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_supplier_payment_supplier_invoice_id", table_name="supplier_payment")
    op.drop_table("supplier_payment")
    supplier_payment_kind.drop(op.get_bind(), checkfirst=True)

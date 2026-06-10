"""procurement: supplier invoices against a commitment / PO (Milestone 4.5)

Revision ID: 0015
Revises: 0014
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

supplier_invoice_status = sa.Enum(
    "received", "approved", "rejected", name="supplier_invoice_status"
)


def upgrade() -> None:
    op.create_table(
        "supplier_invoice",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "commitment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("commitment.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("status", supplier_invoice_status, nullable=False, server_default="received"),
        sa.Column("invoice_date", sa.Date(), nullable=True),
        sa.Column("note", sa.String(length=1000), nullable=False, server_default=""),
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
    op.create_index(
        "ix_supplier_invoice_commitment_id", "supplier_invoice", ["commitment_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_supplier_invoice_commitment_id", table_name="supplier_invoice")
    op.drop_table("supplier_invoice")
    supplier_invoice_status.drop(op.get_bind(), checkfirst=True)

"""Thai AP withholding: supplier_invoice withholding_tax_rate + retention_rate (ADR-025 Phase 3a)

Adds percent-of-amount withholding fields to supplier_invoice. They reduce the cash paid now (the
net payable), NOT the cost booked — an approved invoice still posts the gross amount to Cost Control.
NOT NULL with a server default of 0 so existing rows backfill cleanly (see [[ADR-025-Procurement-IA-Segregation-of-Duties]]).

Revision ID: 0021
Revises: 0020
Create Date: 2026-06-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "supplier_invoice",
        sa.Column(
            "withholding_tax_rate",
            sa.Numeric(7, 4, asdecimal=False),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "supplier_invoice",
        sa.Column(
            "retention_rate",
            sa.Numeric(7, 4, asdecimal=False),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("supplier_invoice", "retention_rate")
    op.drop_column("supplier_invoice", "withholding_tax_rate")

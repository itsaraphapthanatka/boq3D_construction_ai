"""Subcontract progress claims (งวดงาน) — ADR-028 / M5 ERP

A periodic %-of-contract billing against a commitment (subcontract). ``cumulative_pct`` tracks work
claimed to date; ``gross_amount`` is the period value snapshotted at record time. On approval the
gross posts as a Cost Control actual (like a supplier invoice).

Revision ID: 0023
Revises: 0022
Create Date: 2026-06-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

progress_claim_status = sa.Enum("draft", "approved", "rejected", name="progress_claim_status")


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
        "progress_claim",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "commitment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("commitment.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("period", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("cumulative_pct", sa.Numeric(7, 4, asdecimal=False), nullable=False),
        sa.Column("gross_amount", sa.Numeric(18, 4, asdecimal=False), nullable=False),
        sa.Column(
            "retention_rate", sa.Numeric(7, 4, asdecimal=False), nullable=False, server_default="0"
        ),
        sa.Column("status", progress_claim_status, nullable=False),
        sa.Column("approved_on", sa.Date(), nullable=True),
        *_audit(),
    )
    op.create_index(
        "ix_progress_claim_commitment_id", "progress_claim", ["commitment_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_progress_claim_commitment_id", table_name="progress_claim")
    op.drop_table("progress_claim")
    progress_claim_status.drop(op.get_bind(), checkfirst=True)

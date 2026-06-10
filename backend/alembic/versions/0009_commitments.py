"""commitments: purchase orders / subcontracts (committed cost) + their lines

Revision ID: 0009
Revises: 0008
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

commitment_status = sa.Enum("draft", "issued", "closed", name="commitment_status")
# Same values as cost_category, but a distinct DB type so each table owns its own enum.
commitment_category = sa.Enum("labor", "material", "equipment", "other", name="commitment_category")


def upgrade() -> None:
    op.create_table(
        "commitment",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "cost_control_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cost_control.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("vendor", sa.String(length=255), nullable=False),
        sa.Column("status", commitment_status, nullable=False, server_default="issued"),
        sa.Column("committed_on", sa.Date(), nullable=True),
        sa.Column("line_count", sa.Integer(), nullable=False, server_default="0"),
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
    op.create_index("ix_commitment_cost_control_id", "commitment", ["cost_control_id"])

    op.create_table(
        "commitment_line",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "commitment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("commitment.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "cost_control_line_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cost_control_line.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", commitment_category, nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_commitment_line_commitment_id", "commitment_line", ["commitment_id"])
    op.create_index(
        "ix_commitment_line_cost_control_line_id", "commitment_line", ["cost_control_line_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_commitment_line_cost_control_line_id", table_name="commitment_line")
    op.drop_index("ix_commitment_line_commitment_id", table_name="commitment_line")
    op.drop_table("commitment_line")
    op.drop_index("ix_commitment_cost_control_id", table_name="commitment")
    op.drop_table("commitment")
    commitment_category.drop(op.get_bind(), checkfirst=True)
    commitment_status.drop(op.get_bind(), checkfirst=True)

"""variations: change orders that revise the budget (+/-) + their lines

Revision ID: 0010
Revises: 0009
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

variation_status = sa.Enum("draft", "approved", "rejected", name="variation_status")
variation_category = sa.Enum("labor", "material", "equipment", "other", name="variation_category")


def upgrade() -> None:
    op.create_table(
        "variation",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "cost_control_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cost_control.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("status", variation_status, nullable=False, server_default="approved"),
        sa.Column("approved_on", sa.Date(), nullable=True),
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
    op.create_index("ix_variation_cost_control_id", "variation", ["cost_control_id"])

    op.create_table(
        "variation_line",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "variation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("variation.id", ondelete="CASCADE"),
            nullable=False,
        ),
        # Nullable: a null line is new scope, not tied to an existing budget line.
        sa.Column(
            "cost_control_line_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cost_control_line.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("category", variation_category, nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_variation_line_variation_id", "variation_line", ["variation_id"])
    op.create_index(
        "ix_variation_line_cost_control_line_id", "variation_line", ["cost_control_line_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_variation_line_cost_control_line_id", table_name="variation_line")
    op.drop_index("ix_variation_line_variation_id", table_name="variation_line")
    op.drop_table("variation_line")
    op.drop_index("ix_variation_cost_control_id", table_name="variation")
    op.drop_table("variation")
    variation_category.drop(op.get_bind(), checkfirst=True)
    variation_status.drop(op.get_bind(), checkfirst=True)

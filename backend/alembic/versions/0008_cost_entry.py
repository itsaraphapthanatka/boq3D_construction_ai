"""cost entries: actual costs booked against a cost-control line (labor / material / equipment / other)

Revision ID: 0008
Revises: 0007
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

cost_category = sa.Enum("labor", "material", "equipment", "other", name="cost_category")


def upgrade() -> None:
    op.create_table(
        "cost_entry",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "cost_control_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cost_control.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "cost_control_line_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cost_control_line.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", cost_category, nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
    )
    op.create_index("ix_cost_entry_cost_control_id", "cost_entry", ["cost_control_id"])
    op.create_index(
        "ix_cost_entry_cost_control_line_id", "cost_entry", ["cost_control_line_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_cost_entry_cost_control_line_id", table_name="cost_entry")
    op.drop_index("ix_cost_entry_cost_control_id", table_name="cost_entry")
    op.drop_table("cost_entry")
    cost_category.drop(op.get_bind(), checkfirst=True)

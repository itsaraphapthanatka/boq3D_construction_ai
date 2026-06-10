"""cost control: register baselined from a BOQ + budget lines (labor / material / equipment)

Revision ID: 0007
Revises: 0006
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

cost_control_status = sa.Enum("open", "closed", name="cost_control_status")


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def _audit() -> list[sa.Column]:
    return [
        *_timestamps(),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "cost_control",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        # No FK to boq: a cost control is a snapshot and must outlive its source BOQ.
        sa.Column("boq_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("status", cost_control_status, nullable=False, server_default="open"),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("line_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("row_version", sa.Integer(), nullable=False, server_default="1"),
        *_audit(),
    )
    op.create_index("ix_cost_control_project_id", "cost_control", ["project_id"])

    op.create_table(
        "cost_control_line",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "cost_control_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cost_control.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("classification_code", sa.String(length=32), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 6), nullable=False),
        sa.Column("budget_labor", sa.Numeric(18, 4), nullable=False, server_default="0"),
        sa.Column("budget_material", sa.Numeric(18, 4), nullable=False, server_default="0"),
        sa.Column("budget_equipment", sa.Numeric(18, 4), nullable=False, server_default="0"),
        sa.Column("budget_unallocated", sa.Numeric(18, 4), nullable=False, server_default="0"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
    )
    op.create_index(
        "ix_cost_control_line_cost_control_id", "cost_control_line", ["cost_control_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_cost_control_line_cost_control_id", table_name="cost_control_line")
    op.drop_table("cost_control_line")
    op.drop_index("ix_cost_control_project_id", table_name="cost_control")
    op.drop_table("cost_control")
    cost_control_status.drop(op.get_bind(), checkfirst=True)

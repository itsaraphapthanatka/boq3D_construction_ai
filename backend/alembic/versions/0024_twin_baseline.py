"""Digital Twin planned-progress baseline (EVM Planned Value) — ADR-030 / M6

Stores the project's planned progress curve as (planned_on, planned_pct) points. Planned Value at a
date is interpolated from these; with EV/AC it yields SV/SPI (the schedule side of EVM).

Revision ID: 0024
Revises: 0023
Create Date: 2026-06-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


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
        "twin_baseline_point",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("planned_on", sa.Date(), nullable=False),
        sa.Column("planned_pct", sa.Numeric(7, 4, asdecimal=False), nullable=False),
        *_audit(),
    )
    op.create_index(
        "ix_twin_baseline_point_project_id", "twin_baseline_point", ["project_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_twin_baseline_point_project_id", table_name="twin_baseline_point")
    op.drop_table("twin_baseline_point")

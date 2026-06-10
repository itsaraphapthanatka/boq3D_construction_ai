"""digital twin: progress snapshots / S-curve (Milestone 6.3)

Revision ID: 0020
Revises: 0019
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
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
        "twin_snapshot",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("captured_on", sa.Date(), nullable=False),
        sa.Column("overall_progress", sa.Numeric(5, 2, asdecimal=False), nullable=False),
        sa.Column("zone_count", sa.Integer(), nullable=False, server_default="0"),
        *_audit(),
        sa.UniqueConstraint("project_id", "captured_on", name="uq_twin_snapshot_project_date"),
    )
    op.create_index("ix_twin_snapshot_project_id", "twin_snapshot", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_twin_snapshot_project_id", table_name="twin_snapshot")
    op.drop_table("twin_snapshot")

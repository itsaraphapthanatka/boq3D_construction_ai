"""procurement: RFQ headers + lines (Milestone 4.2)

Revision ID: 0012
Revises: 0011
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

rfq_status = sa.Enum("draft", "sent", "closed", name="rfq_status")


def upgrade() -> None:
    op.create_table(
        "rfq",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", rfq_status, nullable=False, server_default="draft"),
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
    op.create_index("ix_rfq_project_id", "rfq", ["project_id"])

    op.create_table(
        "rfq_line",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "rfq_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("rfq.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 6), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_rfq_line_rfq_id", "rfq_line", ["rfq_id"])


def downgrade() -> None:
    op.drop_index("ix_rfq_line_rfq_id", table_name="rfq_line")
    op.drop_table("rfq_line")
    op.drop_index("ix_rfq_project_id", table_name="rfq")
    op.drop_table("rfq")
    rfq_status.drop(op.get_bind(), checkfirst=True)

"""digital twin: zones + QC issues (Milestone 6.1)

Revision ID: 0019
Revises: 0018
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

issue_severity = sa.Enum("low", "medium", "high", "critical", name="issue_severity")
issue_status = sa.Enum("open", "in_progress", "closed", name="issue_status")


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
        "twin_zone",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("progress_percent", sa.Numeric(5, 2, asdecimal=False), nullable=False,
                  server_default="0"),
        *_audit(),
        sa.UniqueConstraint("project_id", "name", name="uq_twin_zone_project_name"),
    )
    op.create_index("ix_twin_zone_project_id", "twin_zone", ["project_id"])

    op.create_table(
        "twin_issue",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "zone_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("twin_zone.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("element_guid", sa.String(length=255), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=2000), nullable=False, server_default=""),
        sa.Column("severity", issue_severity, nullable=False),
        sa.Column("status", issue_status, nullable=False, server_default="open"),
        sa.Column("raised_on", sa.Date(), nullable=True),
        *_audit(),
    )
    op.create_index("ix_twin_issue_project_id", "twin_issue", ["project_id"])
    op.create_index("ix_twin_issue_zone_id", "twin_issue", ["zone_id"])


def downgrade() -> None:
    op.drop_index("ix_twin_issue_zone_id", table_name="twin_issue")
    op.drop_index("ix_twin_issue_project_id", table_name="twin_issue")
    op.drop_table("twin_issue")
    op.drop_index("ix_twin_zone_project_id", table_name="twin_zone")
    op.drop_table("twin_zone")
    issue_status.drop(op.get_bind(), checkfirst=True)
    issue_severity.drop(op.get_bind(), checkfirst=True)

"""procurement: org-level supplier master (Milestone 4.1)

Revision ID: 0011
Revises: 0010
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

supplier_status = sa.Enum("active", "archived", name="supplier_status")


def upgrade() -> None:
    op.create_table(
        "supplier",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column("contact_phone", sa.String(length=64), nullable=True),
        sa.Column("status", supplier_status, nullable=False, server_default="active"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.UniqueConstraint("org_id", "code", name="uq_supplier_org_code"),
    )
    op.create_index("ix_supplier_org_id", "supplier", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_supplier_org_id", table_name="supplier")
    op.drop_table("supplier")
    supplier_status.drop(op.get_bind(), checkfirst=True)

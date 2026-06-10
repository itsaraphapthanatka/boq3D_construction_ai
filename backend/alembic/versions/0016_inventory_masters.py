"""inventory: item + warehouse masters (Milestone 5.1)

Revision ID: 0016
Revises: 0015
Create Date: 2026-06-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

inventory_status = sa.Enum("active", "archived", name="inventory_status")
# Same values, distinct DB type so each table owns its own enum.
warehouse_status = sa.Enum("active", "archived", name="warehouse_status")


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
        "inventory_item",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("status", inventory_status, nullable=False, server_default="active"),
        *_audit(),
        sa.UniqueConstraint("org_id", "code", name="uq_inventory_item_org_code"),
    )
    op.create_index("ix_inventory_item_org_id", "inventory_item", ["org_id"])

    op.create_table(
        "warehouse",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("status", warehouse_status, nullable=False, server_default="active"),
        *_audit(),
        sa.UniqueConstraint("org_id", "code", name="uq_warehouse_org_code"),
    )
    op.create_index("ix_warehouse_org_id", "warehouse", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_warehouse_org_id", table_name="warehouse")
    op.drop_table("warehouse")
    op.drop_index("ix_inventory_item_org_id", table_name="inventory_item")
    op.drop_table("inventory_item")
    warehouse_status.drop(op.get_bind(), checkfirst=True)
    inventory_status.drop(op.get_bind(), checkfirst=True)

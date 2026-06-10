"""rate cards, rate card items, boq markup + applied rate card

Revision ID: 0004
Revises: 0003
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

rate_card_status = sa.Enum("active", "archived", name="rate_card_status")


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
        "rate_card",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("status", rate_card_status, nullable=False, server_default="active"),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("source", sa.String(length=255), nullable=True),
        *_audit(),
    )
    op.create_index("ix_rate_card_org_id", "rate_card", ["org_id"])

    op.create_table(
        "rate_card_item",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "rate_card_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("rate_card.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("classification_code", sa.String(length=32), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=True),
        sa.Column("rate", sa.Numeric(18, 4), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("rate_card_id", "classification_code", "unit", name="uq_rate_card_item"),
    )
    op.create_index("ix_rate_card_item_rate_card_id", "rate_card_item", ["rate_card_id"])

    op.add_column(
        "boq", sa.Column("overhead_pct", sa.Numeric(7, 4), nullable=False, server_default="0")
    )
    op.add_column(
        "boq", sa.Column("profit_pct", sa.Numeric(7, 4), nullable=False, server_default="0")
    )
    op.add_column(
        "boq", sa.Column("contingency_pct", sa.Numeric(7, 4), nullable=False, server_default="0")
    )
    op.add_column("boq", sa.Column("rate_card_id", sa.Uuid(as_uuid=True), nullable=True))


def downgrade() -> None:
    op.drop_column("boq", "rate_card_id")
    op.drop_column("boq", "contingency_pct")
    op.drop_column("boq", "profit_pct")
    op.drop_column("boq", "overhead_pct")
    op.drop_index("ix_rate_card_item_rate_card_id", table_name="rate_card_item")
    op.drop_table("rate_card_item")
    op.drop_index("ix_rate_card_org_id", table_name="rate_card")
    op.drop_table("rate_card")
    rate_card_status.drop(op.get_bind(), checkfirst=True)

"""classification, boq, boq items, traceability, audit log

Revision ID: 0003
Revises: 0002
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

boq_status = sa.Enum("draft", "final", name="boq_status")
_json = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _audit() -> list[sa.Column]:
    return [
        *_timestamps(),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "classification_system",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        *_timestamps(),
    )
    op.create_index("ix_classification_system_org_id", "classification_system", ["org_id"])

    op.create_table(
        "classification_code",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "system_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("classification_system.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column(
            "parent_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("classification_code.id", ondelete="SET NULL"),
            nullable=True,
        ),
        *_timestamps(),
        sa.UniqueConstraint("system_id", "code", name="uq_classification_code"),
    )
    op.create_index("ix_classification_code_system_id", "classification_code", ["system_id"])

    op.create_table(
        "classification_mapping",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "system_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("classification_system.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ifc_type", sa.String(length=128), nullable=False),
        sa.Column("predefined_type", sa.String(length=128), nullable=True),
        sa.Column(
            "classification_code_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("classification_code.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
        *_timestamps(),
    )
    op.create_index("ix_classification_mapping_system_id", "classification_mapping", ["system_id"])
    op.create_index("ix_classification_mapping_ifc_type", "classification_mapping", ["ifc_type"])

    op.create_table(
        "boq",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "model_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("model_version.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "classification_system_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("classification_system.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("status", boq_status, nullable=False, server_default="draft"),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finalized_by", sa.Uuid(as_uuid=True), nullable=True),
        *_audit(),
    )
    op.create_index("ix_boq_project_id", "boq", ["project_id"])

    op.create_table(
        "boq_item",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "boq_id", sa.Uuid(as_uuid=True), sa.ForeignKey("boq.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("classification_code", sa.String(length=32), nullable=False),
        sa.Column("classification_title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("quantity_kind", sa.String(length=16), nullable=False),
        sa.Column("source_quantity", sa.Numeric(18, 6), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 6), nullable=False),
        sa.Column("is_overridden", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("override_reason", sa.String(length=2000), nullable=True),
        sa.Column("rate", sa.Numeric(18, 4), nullable=True),
        sa.Column("amount", sa.Numeric(18, 4), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("row_version", sa.Integer(), nullable=False, server_default="1"),
        *_timestamps(),
    )
    op.create_index("ix_boq_item_boq_id", "boq_item", ["boq_id"])

    op.create_table(
        "boq_item_element",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "boq_item_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("boq_item.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("element_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("quantity_contribution", sa.Numeric(18, 6), nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_boq_item_element_boq_item_id", "boq_item_element", ["boq_item_id"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("actor_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("before", _json, nullable=False),
        sa.Column("after", _json, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_audit_log_org_id", "audit_log", ["org_id"])
    op.create_index("ix_audit_log_entity", "audit_log", ["entity_type", "entity_id"])


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_table("boq_item_element")
    op.drop_table("boq_item")
    op.drop_table("boq")
    op.drop_table("classification_mapping")
    op.drop_table("classification_code")
    op.drop_table("classification_system")
    boq_status.drop(op.get_bind(), checkfirst=True)

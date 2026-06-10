"""projects, model versions, elements, element quantities

Revision ID: 0002
Revises: 0001
Create Date: 2026-06-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

project_status = sa.Enum("active", "archived", name="project_status")
model_status = sa.Enum("uploaded", "parsing", "ready", "failed", name="model_status")
ifc_schema = sa.Enum("IFC2X3", "IFC4", "IFC4X3", "UNKNOWN", name="ifc_schema")
quantity_kind = sa.Enum("length", "area", "volume", "count", "weight", name="quantity_kind")
quantity_source = sa.Enum("ifc_base_quantity", "derived", name="quantity_source")

_json = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def _audit_columns() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), nullable=True),
    ]


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "project",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=2000), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("status", project_status, nullable=False, server_default="active"),
        *_audit_columns(),
        sa.UniqueConstraint("org_id", "code", name="uq_project_org_code"),
    )
    op.create_index("ix_project_org_id", "project", ["org_id"])

    op.create_table(
        "model_version",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=512), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("status", model_status, nullable=False, server_default="uploaded"),
        sa.Column("ifc_schema", ifc_schema, nullable=False, server_default="UNKNOWN"),
        sa.Column("element_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("parse_error", sa.String(length=2000), nullable=True),
        sa.Column("parse_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("parse_finished_at", sa.DateTime(timezone=True), nullable=True),
        *_audit_columns(),
        sa.UniqueConstraint("project_id", "version_no", name="uq_model_version_project_no"),
    )
    op.create_index("ix_model_version_project_id", "model_version", ["project_id"])

    op.create_table(
        "element",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "model_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("model_version.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ifc_guid", sa.String(length=64), nullable=False),
        sa.Column("ifc_type", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=512), nullable=True),
        sa.Column("predefined_type", sa.String(length=128), nullable=True),
        sa.Column("storey", sa.String(length=255), nullable=True),
        sa.Column("material", sa.String(length=255), nullable=True),
        sa.Column("properties", _json, nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("model_version_id", "ifc_guid", name="uq_element_mv_guid"),
    )
    op.create_index("ix_element_model_version_id", "element", ["model_version_id"])
    op.create_index("ix_element_mv_type", "element", ["model_version_id", "ifc_type"])
    if op.get_bind().dialect.name == "postgresql":
        op.create_index(
            "ix_element_properties_gin", "element", ["properties"], postgresql_using="gin"
        )

    op.create_table(
        "element_quantity",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "element_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("element.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", quantity_kind, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("value", sa.Numeric(18, 6), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("source", quantity_source, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_element_quantity_element_id", "element_quantity", ["element_id"])


def downgrade() -> None:
    op.drop_table("element_quantity")
    op.drop_table("element")
    op.drop_table("model_version")
    op.drop_table("project")
    bind = op.get_bind()
    for enum in (quantity_source, quantity_kind, ifc_schema, model_status, project_status):
        enum.drop(bind, checkfirst=True)

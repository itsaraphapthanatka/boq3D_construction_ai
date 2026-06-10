"""Declarative base and shared column mixins.

Identity tables use portable types (Uuid, DateTime(timezone=True), Enum) so the same
models run on PostgreSQL (production) and SQLite (tests). Audit ``*_by`` columns are
introduced with the domain tables in Phase 1.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def enum_values(enum_cls: type[Enum]) -> Sequence[str]:
    """For SQLAlchemy ``Enum`` columns: persist member *values* (not names), so native
    database enums match the values declared in Alembic migrations (e.g. IfcSchema.ifc4
    → 'IFC4'). Without this, names and migration values can diverge on PostgreSQL."""
    return [str(member.value) for member in enum_cls]


class Base(DeclarativeBase):
    pass


class UuidPkMixin:
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AuditMixin(TimestampMixin):
    """Timestamps plus the acting user (nullable — system/bootstrap actions have no actor)."""

    created_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

"""Framework-free domain entities and value objects for the identity context."""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


class Role(enum.StrEnum):
    """Authorization role."""

    admin = "admin"
    commercial_lead = "commercial_lead"
    viewer = "viewer"


@dataclass(slots=True)
class Organization:
    id: UUID
    name: str
    slug: str


@dataclass(slots=True)
class User:
    id: UUID
    org_id: UUID
    email: str
    full_name: str
    role: Role
    hashed_password: str
    is_active: bool = True


@dataclass(slots=True)
class StoredRefreshToken:
    """A persisted refresh token record, used for rotation and revocation."""

    id: UUID
    user_id: UUID
    jti: str
    token_hash: str
    expires_at: datetime
    revoked_at: datetime | None = None

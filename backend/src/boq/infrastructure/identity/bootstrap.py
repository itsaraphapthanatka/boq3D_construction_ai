"""First-run bootstrap: ensure a default organization and an admin user exist.

Idempotent and guarded — only runs when bootstrap settings are provided.
"""

from __future__ import annotations

import structlog

from boq.core.config import Settings
from boq.domain.identity.entities import Role
from boq.infrastructure.db.session import Database
from boq.infrastructure.identity.models import OrganizationModel, UserModel
from boq.infrastructure.security.hasher import Argon2PasswordHasher

_log = structlog.get_logger("bootstrap")


async def bootstrap_admin(db: Database, settings: Settings) -> None:
    if not (settings.bootstrap_admin_email and settings.bootstrap_admin_password):
        return
    from sqlalchemy import select

    hasher = Argon2PasswordHasher()
    async with db.sessionmaker() as session:
        existing = await session.execute(
            select(UserModel).where(UserModel.email == settings.bootstrap_admin_email)
        )
        if existing.scalar_one_or_none() is not None:
            return
        org_result = await session.execute(
            select(OrganizationModel).where(OrganizationModel.slug == "default")
        )
        org = org_result.scalar_one_or_none()
        if org is None:
            org = OrganizationModel(name=settings.bootstrap_org_name, slug="default")
            session.add(org)
            await session.flush()
        session.add(
            UserModel(
                org_id=org.id,
                email=settings.bootstrap_admin_email,
                full_name="Administrator",
                role=Role.admin,
                hashed_password=hasher.hash(settings.bootstrap_admin_password),
                is_active=True,
            )
        )
        await session.commit()
        _log.info("bootstrap_admin_created", email=settings.bootstrap_admin_email)

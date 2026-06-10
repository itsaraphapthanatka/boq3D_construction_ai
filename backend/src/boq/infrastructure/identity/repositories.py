"""SQLAlchemy implementations of the identity repository ports."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from boq.application.identity.ports import RefreshTokenRepository, UserRepository
from boq.domain.identity.entities import StoredRefreshToken, User
from boq.infrastructure.identity.models import RefreshTokenModel, UserModel


def _to_user(model: UserModel) -> User:
    return User(
        id=model.id,
        org_id=model.org_id,
        email=model.email,
        full_name=model.full_name,
        role=model.role,
        hashed_password=model.hashed_password,
        is_active=model.is_active,
    )


class SqlAlchemyUserRepository(UserRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_email(self, email: str) -> User | None:
        result = await self._session.execute(select(UserModel).where(UserModel.email == email))
        model = result.scalar_one_or_none()
        return _to_user(model) if model else None

    async def get_by_id(self, user_id: UUID) -> User | None:
        model = await self._session.get(UserModel, user_id)
        return _to_user(model) if model else None

    async def add(self, user: User) -> User:
        model = UserModel(
            id=user.id,
            org_id=user.org_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            hashed_password=user.hashed_password,
            is_active=user.is_active,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_user(model)

    async def list(self, *, limit: int, offset: int) -> list[User]:
        result = await self._session.execute(
            select(UserModel).order_by(UserModel.created_at).limit(limit).offset(offset)
        )
        return [_to_user(m) for m in result.scalars().all()]


class SqlAlchemyRefreshTokenRepository(RefreshTokenRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def store(
        self, *, user_id: UUID, jti: str, token_hash: str, expires_at: datetime
    ) -> None:
        self._session.add(
            RefreshTokenModel(
                user_id=user_id, jti=jti, token_hash=token_hash, expires_at=expires_at
            )
        )
        await self._session.flush()

    async def get_active(self, jti: str) -> StoredRefreshToken | None:
        result = await self._session.execute(
            select(RefreshTokenModel).where(
                RefreshTokenModel.jti == jti, RefreshTokenModel.revoked_at.is_(None)
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return StoredRefreshToken(
            id=model.id,
            user_id=model.user_id,
            jti=model.jti,
            token_hash=model.token_hash,
            expires_at=model.expires_at,
            revoked_at=model.revoked_at,
        )

    async def revoke(self, jti: str) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.jti == jti, RefreshTokenModel.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )

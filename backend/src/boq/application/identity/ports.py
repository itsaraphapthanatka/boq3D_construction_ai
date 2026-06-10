"""Ports (interfaces) the identity use cases depend on.

Implementations live in the infrastructure layer; the application/domain layers
never import infrastructure.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Protocol
from uuid import UUID

from boq.domain.identity.entities import StoredRefreshToken, User


class UserRepository(ABC):
    @abstractmethod
    async def get_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    async def get_by_id(self, user_id: UUID) -> User | None: ...

    @abstractmethod
    async def add(self, user: User) -> User: ...

    @abstractmethod
    async def list(self, *, limit: int, offset: int) -> list[User]: ...


class RefreshTokenRepository(ABC):
    @abstractmethod
    async def store(
        self, *, user_id: UUID, jti: str, token_hash: str, expires_at: datetime
    ) -> None: ...

    @abstractmethod
    async def get_active(self, jti: str) -> StoredRefreshToken | None: ...

    @abstractmethod
    async def revoke(self, jti: str) -> None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str, hashed: str) -> bool: ...


class TokenService(Protocol):
    def create_access_token(self, *, subject: str, role: str, org_id: str) -> str: ...

    def create_refresh_token(self, *, subject: str, jti: str) -> tuple[str, datetime]: ...

    def decode(self, token: str) -> dict[str, object]: ...

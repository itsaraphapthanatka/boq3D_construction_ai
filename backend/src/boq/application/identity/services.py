"""Identity use cases: authentication, token rotation, and user management."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from uuid import UUID, uuid4

from boq.application.identity.ports import (
    PasswordHasher,
    RefreshTokenRepository,
    TokenService,
    UserRepository,
)
from boq.domain.identity.entities import Role, User
from boq.domain.identity.exceptions import (
    InactiveUser,
    InvalidCredentials,
    InvalidToken,
    UserAlreadyExists,
)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "bearer"


class AuthService:
    """Authenticates users and issues/rotates JWT token pairs."""

    def __init__(
        self,
        *,
        users: UserRepository,
        refresh_tokens: RefreshTokenRepository,
        hasher: PasswordHasher,
        tokens: TokenService,
        access_ttl_seconds: int,
    ) -> None:
        self._users = users
        self._refresh = refresh_tokens
        self._hasher = hasher
        self._tokens = tokens
        self._access_ttl = access_ttl_seconds

    async def authenticate(self, *, email: str, password: str) -> TokenPair:
        user = await self._users.get_by_email(email)
        # Verify even when the user is missing, to avoid leaking existence via timing.
        placeholder = "$argon2id$v=19$m=65536,t=3,p=4$x$x"
        if user is None:
            self._hasher.verify(password, placeholder)
            raise InvalidCredentials
        if not self._hasher.verify(password, user.hashed_password):
            raise InvalidCredentials
        if not user.is_active:
            raise InactiveUser
        return await self._issue(user)

    async def refresh(self, *, refresh_token: str) -> TokenPair:
        payload = self._decode(refresh_token, expected_type="refresh")
        jti = str(payload.get("jti", ""))
        stored = await self._refresh.get_active(jti)
        if stored is None or stored.token_hash != _sha256(refresh_token):
            raise InvalidToken
        await self._refresh.revoke(jti)  # one-time use: rotate
        user = await self._users.get_by_id(UUID(str(payload["sub"])))
        if user is None or not user.is_active:
            raise InvalidToken
        return await self._issue(user)

    async def logout(self, *, refresh_token: str) -> None:
        try:
            payload = self._decode(refresh_token, expected_type="refresh")
        except InvalidToken:
            return  # already invalid; nothing to revoke
        await self._refresh.revoke(str(payload.get("jti", "")))

    async def _issue(self, user: User) -> TokenPair:
        access = self._tokens.create_access_token(
            subject=str(user.id), role=user.role.value, org_id=str(user.org_id)
        )
        jti = uuid4().hex
        refresh, expires_at = self._tokens.create_refresh_token(subject=str(user.id), jti=jti)
        await self._refresh.store(
            user_id=user.id, jti=jti, token_hash=_sha256(refresh), expires_at=expires_at
        )
        return TokenPair(access_token=access, refresh_token=refresh, expires_in=self._access_ttl)

    def _decode(self, token: str, *, expected_type: str) -> dict[str, object]:
        try:
            payload = self._tokens.decode(token)
        except Exception as exc:  # noqa: BLE001 — any decode failure is an invalid token
            raise InvalidToken from exc
        if payload.get("type") != expected_type:
            raise InvalidToken
        return payload


class UserService:
    """Administrative user management."""

    def __init__(self, *, users: UserRepository, hasher: PasswordHasher) -> None:
        self._users = users
        self._hasher = hasher

    async def create_user(
        self,
        *,
        org_id: UUID,
        email: str,
        full_name: str,
        password: str,
        role: Role,
    ) -> User:
        if await self._users.get_by_email(email) is not None:
            raise UserAlreadyExists
        user = User(
            id=uuid4(),
            org_id=org_id,
            email=email,
            full_name=full_name,
            role=role,
            hashed_password=self._hasher.hash(password),
            is_active=True,
        )
        return await self._users.add(user)

    async def list_users(self, *, limit: int = 50, offset: int = 0) -> list[User]:
        return await self._users.list(limit=limit, offset=offset)

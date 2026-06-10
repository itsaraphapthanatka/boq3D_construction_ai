"""PyJWT-based token service (implements the TokenService port)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt


class JwtTokenService:
    def __init__(
        self,
        *,
        secret: str,
        algorithm: str,
        access_ttl_seconds: int,
        refresh_ttl_seconds: int,
    ) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._access_ttl = access_ttl_seconds
        self._refresh_ttl = refresh_ttl_seconds

    def create_access_token(self, *, subject: str, role: str, org_id: str) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": subject,
            "role": role,
            "org": org_id,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(seconds=self._access_ttl),
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def create_refresh_token(self, *, subject: str, jti: str) -> tuple[str, datetime]:
        now = datetime.now(UTC)
        expires_at = now + timedelta(seconds=self._refresh_ttl)
        payload = {"sub": subject, "jti": jti, "type": "refresh", "iat": now, "exp": expires_at}
        return jwt.encode(payload, self._secret, algorithm=self._algorithm), expires_at

    def decode(self, token: str) -> dict[str, object]:
        return jwt.decode(token, self._secret, algorithms=[self._algorithm])

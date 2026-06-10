from __future__ import annotations

import jwt
import pytest

from boq.infrastructure.security.hasher import Argon2PasswordHasher
from boq.infrastructure.security.jwt import JwtTokenService

SECRET = "unit-test-secret-key-which-is-long-enough-123456"
OTHER_SECRET = "a-different-secret-key-also-long-enough-7890abcd"


def _token_service(secret: str = SECRET) -> JwtTokenService:
    return JwtTokenService(
        secret=secret, algorithm="HS256", access_ttl_seconds=900, refresh_ttl_seconds=1000
    )


def test_password_hash_and_verify() -> None:
    hasher = Argon2PasswordHasher()
    hashed = hasher.hash("s3cret-password")
    assert hashed != "s3cret-password"
    assert hasher.verify("s3cret-password", hashed) is True
    assert hasher.verify("wrong-password", hashed) is False


def test_password_verify_handles_malformed_hash() -> None:
    assert Argon2PasswordHasher().verify("whatever", "not-a-valid-hash") is False


def test_access_token_roundtrip() -> None:
    service = _token_service()
    token = service.create_access_token(subject="user-1", role="admin", org_id="org-1")
    payload = service.decode(token)
    assert payload["sub"] == "user-1"
    assert payload["role"] == "admin"
    assert payload["org"] == "org-1"
    assert payload["type"] == "access"


def test_refresh_token_carries_jti() -> None:
    service = _token_service()
    token, expires_at = service.create_refresh_token(subject="user-1", jti="jti-123")
    payload = service.decode(token)
    assert payload["jti"] == "jti-123"
    assert payload["type"] == "refresh"
    assert expires_at is not None


def test_decode_rejects_tampered_signature() -> None:
    token = _token_service().create_access_token(subject="user-1", role="admin", org_id="org-1")
    with pytest.raises(jwt.PyJWTError):
        _token_service(OTHER_SECRET).decode(token)

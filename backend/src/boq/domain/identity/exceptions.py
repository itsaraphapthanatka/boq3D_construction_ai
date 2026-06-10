"""Domain exceptions for the identity context (framework-agnostic)."""

from __future__ import annotations


class IdentityError(Exception):
    """Base class for identity domain errors."""


class InvalidCredentials(IdentityError):
    pass


class InactiveUser(IdentityError):
    pass


class UserAlreadyExists(IdentityError):
    pass


class UserNotFound(IdentityError):
    pass


class InvalidToken(IdentityError):
    pass

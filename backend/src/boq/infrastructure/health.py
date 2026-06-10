"""Pluggable readiness-check registry.

Backing-service checks (PostgreSQL, Redis, Qdrant, object storage) register here as
they are introduced in later phases; the readiness probe aggregates them.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

HealthCheck = Callable[[], Awaitable[bool]]


class HealthRegistry:
    """Holds named async readiness checks and runs them defensively."""

    def __init__(self) -> None:
        self._checks: dict[str, HealthCheck] = {}

    def register(self, name: str, check: HealthCheck) -> None:
        self._checks[name] = check

    async def run(self) -> dict[str, bool]:
        results: dict[str, bool] = {}
        for name, check in self._checks.items():
            try:
                results[name] = await check()
            except Exception:
                results[name] = False
        return results

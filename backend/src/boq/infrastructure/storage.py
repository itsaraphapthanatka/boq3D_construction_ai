"""Local filesystem storage adapter (StoragePort) — ADR-009.

File IO runs in a worker thread so it never blocks the event loop. The same port can
be re-implemented for S3/MinIO with no changes to domain or application code.
"""

from __future__ import annotations

import asyncio
from pathlib import Path


class LocalFileStorage:
    def __init__(self, base_path: str | Path) -> None:
        self._base = Path(base_path)

    def _full_path(self, key: str) -> Path:
        path = (self._base / key).resolve()
        base = self._base.resolve()
        if base not in path.parents and path != base:
            raise ValueError(f"Invalid storage key (path traversal): {key!r}")
        return path

    def _save_sync(self, key: str, data: bytes) -> None:
        path = self._full_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    async def save(self, key: str, data: bytes) -> None:
        await asyncio.to_thread(self._save_sync, key, data)

    async def read(self, key: str) -> bytes:
        return await asyncio.to_thread(self._full_path(key).read_bytes)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._full_path(key).unlink, True)

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self._full_path(key).exists)

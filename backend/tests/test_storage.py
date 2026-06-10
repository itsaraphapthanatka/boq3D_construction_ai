from __future__ import annotations

from pathlib import Path

import pytest

from boq.infrastructure.storage import LocalFileStorage


async def test_local_storage_roundtrip(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    await storage.save("projects/a/models/x.ifc", b"hello-ifc")
    assert await storage.exists("projects/a/models/x.ifc") is True
    assert await storage.read("projects/a/models/x.ifc") == b"hello-ifc"
    await storage.delete("projects/a/models/x.ifc")
    assert await storage.exists("projects/a/models/x.ifc") is False


async def test_local_storage_rejects_path_traversal(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    with pytest.raises(ValueError):
        await storage.save("../escape.ifc", b"x")

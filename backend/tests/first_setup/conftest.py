"""An art root with art in three folders, and an app whose Curator has a stored
model that follows the scripts that a test gives it, one for each task."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection
from support.client import wait_for_initial_scan
from support.curator_runs import mark_folders, stored
from support.files import make_image
from support.scripted_model import Script

# How many works of art each folder holds.
ART = {"By Artist/Signac": 10, "Portraits": 2, "Seascapes": 2}


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    for index, (folder, count) in enumerate(ART.items()):
        for number in range(count):
            color = (number * 20, 90 + index * 40, 160)
            make_image(root / folder / f"Work {number}.jpg", color)
    make_image(root / "Family photos" / "IMG_0001.jpg", (200, 180, 160))
    return root


@pytest.fixture
def scripts() -> list[Script]:
    """The scripts of the coming tasks, which a test adds to."""
    return []


@pytest.fixture
def marks() -> dict[str, str]:
    """What the folders are marked as."""
    return {"By Artist": "art", "Portraits": "art", "Seascapes": "art"}


@pytest.fixture
def client(
    settings: Settings, scripts: list[Script], marks: dict[str, str]
) -> Iterator[TestClient]:
    stored(settings.data_dir, at_once=1)

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield scripts.pop(0).model()

    with TestClient(create_app(settings, connect=connect)) as test_client:
        wait_for_initial_scan(test_client)
        mark_folders(test_client, marks)
        yield test_client

"""An app whose Curator works with the scripted models that a test gives it, one
for each task, and a stored model."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection
from support.client import wait_for_initial_scan
from support.curator_runs import MARKS, mark_folders, seeing, stored
from support.scripted_model import Script


@pytest.fixture
def scripts() -> list[Script]:
    """The scripts of the coming tasks, which a test adds to."""
    return []


@pytest.fixture
def marks() -> dict[str, str]:
    """What the folders of the art root hold."""
    return MARKS


@pytest.fixture
def client(
    settings: Settings, scripts: list[Script], marks: dict[str, str]
) -> Iterator[TestClient]:
    seeing(stored(settings.data_dir))

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield scripts.pop(0).model()

    with TestClient(create_app(settings, connect=connect)) as test_client:
        wait_for_initial_scan(test_client)
        mark_folders(test_client, marks)
        yield test_client

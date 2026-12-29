"""The Artwall of the tests around it, with a model for the Curator that follows the
scripts of a test, one for each task, and in Dutch."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection
from artwall.curator.queue import runner
from support.client import wait_for_initial_scan
from support.curator_runs import only_sources, stored
from support.edit_requests import save
from support.language_requests import speak
from support.naming import switch_source
from support.scripted_model import Script
from support.translating import HARVEST, Opened, match
from support.translating_works import MUSEUM, in_english


@pytest.fixture(autouse=True)
def looks_often(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the queue see soon what nobody tells it."""
    monkeypatch.setattr(runner, "LOOK_SECONDS", 0.05)


@pytest.fixture
def scripts() -> list[Script | Model]:
    """The scripts of the coming tasks, or their models, which a test adds to."""
    return []


@pytest.fixture
def opened(here: Settings, scripts: list[Script | Model]) -> Opened:
    stored(here.data_dir)

    @asynccontextmanager
    async def connect(_: Connection) -> AsyncIterator[Model]:
        next_one = scripts.pop(0)
        yield next_one.model() if isinstance(next_one, Script) else next_one

    @contextmanager
    def open_app() -> Iterator[TestClient]:
        with TestClient(create_app(here, connect=connect)) as client:
            wait_for_initial_scan(client)
            yield client

    return open_app


@pytest.fixture
def harvest(client: TestClient) -> TestClient:
    """An Artwall in Dutch, with a harvest that a museum had in English, by nobody
    known."""
    only_sources(client)
    for source in ("Wikidata", "Rijksmuseum"):
        switch_source(client, source, on=True)
    match(client, HARVEST, "The Harvest", MUSEUM, artist=None)
    save(client, {"artist": None}, HARVEST)
    in_english(client)
    speak(client, "nl")
    return client

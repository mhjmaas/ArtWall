"""The Artwall of the tests around it, with a model that translates all it is asked for,
three works in English, and lists with entries of the user, in Dutch since."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core import busy_database
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection
from artwall.curator.queue import runner
from support.client import wait_for_initial_scan
from support.curator_runs import only_sources, stored
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.many_translations import carried_out, texts_from_before
from support.naming import switch_source
from support.translating import Opened
from support.translator import Translator


@pytest.fixture(autouse=True)
def soon(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the queue see soon what nobody tells it."""
    monkeypatch.setattr(runner, "LOOK_SECONDS", 0.05)
    monkeypatch.setattr(busy_database, "RETRY_SECONDS", 0.01)


@pytest.fixture
def translator() -> Translator:
    return Translator()


@pytest.fixture
def opened(here: Settings, translator: Translator) -> Opened:
    @asynccontextmanager
    async def connect(_: Connection) -> AsyncIterator[Model]:
        yield translator.model()

    @contextmanager
    def open_app() -> Iterator[TestClient]:
        stored(here.data_dir)
        with TestClient(create_app(here, connect=connect)) as client:
            wait_for_initial_scan(client)
            yield client

    return open_app


@pytest.fixture
def before(client: TestClient, wikidata: Wikidata) -> TestClient:
    """The same while it is still in English."""
    only_sources(client)
    switch_source(client, "Wikidata", on=True)
    texts_from_before(client, wikidata)
    return client


@pytest.fixture
def dutch_wall(before: TestClient) -> TestClient:
    speak(before, "nl")
    return before


@pytest.fixture
def both(dutch_wall: TestClient, translator: Translator) -> TestClient:
    """All of it in English and in Dutch, while Artwall is in English."""
    carried_out(dutch_wall)
    speak(dutch_wall, "en")
    translator.asked.clear()
    return dutch_wall

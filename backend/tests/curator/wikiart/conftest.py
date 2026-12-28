"""An app whose Curator can search a museum first, and then WikiArt with the user's
keys, with the scripted models that a test gives it."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection
from support.client import wait_for_initial_scan
from support.curator_runs import artwork_id, mark_folders, only_sources, seeing, stored
from support.fake_source import Museum
from support.fake_wikiart import WikiArt
from support.scripted_model import Script
from support.wikiart_requests import give_keys


@pytest.fixture
def scripts() -> list[Script]:
    """The scripts of the coming tasks, which a test adds to."""
    return []


@pytest.fixture
def client(
    settings: Settings, scripts: list[Script], museum: Museum, wikiart: WikiArt
) -> Iterator[TestClient]:
    seeing(stored(settings.data_dir, at_once=1))

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield scripts.pop(0).model()

    museum.answers["/search"] = {"data": []}
    at_fake = replace(settings, wikiart_address=wikiart.base)
    with TestClient(create_app(at_fake, connect=connect)) as test_client:
        wait_for_initial_scan(test_client)
        mark_folders(test_client)
        only_sources(test_client, museum)
        give_keys(test_client)
        yield test_client


@pytest.fixture
def signac(client: TestClient) -> str:
    """The ID of the Signac, which only WikiArt has."""
    return artwork_id(client, "Paul Signac - La Rochelle.jpg")

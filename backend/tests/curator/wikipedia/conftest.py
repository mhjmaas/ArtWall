"""An app whose Curator can search a museum and Wikidata, and read Wikipedia, with the
scripted models that a test gives it."""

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
from support.fake_wikidata import (
    Wikidata,
    in_wikipedia,
    item_id,
    name,
    open_wikidata,
    time_value,
    wikipedia_at,
    work,
)
from support.scripted_model import Script

ARTICLE = "La Rochelle is a painting by Paul Signac of the old harbour. " * 5


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    with open_wikidata() as wikidata:
        wikidata.items["Q34"] = name("Paul Signac")
        wikidata.items["Q30"] = in_wikipedia(
            work(
                {"en": "La Rochelle"},
                description="painting by Paul Signac",
                P170=[item_id("Q34")],
                P571=[time_value("+1912-00-00T00:00:00Z")],
            ),
            en="La Rochelle (Signac)",
        )
        wikidata.articles["en"] = {"La Rochelle (Signac)": ("Q30", ARTICLE)}
        yield wikidata


@pytest.fixture
def scripts() -> list[Script]:
    """The scripts of the coming tasks, which a test adds to."""
    return []


@pytest.fixture
def client(
    settings: Settings,
    scripts: list[Script],
    museum: Museum,
    wikidata: Wikidata,
    wikiart: WikiArt,
) -> Iterator[TestClient]:
    seeing(stored(settings.data_dir, at_once=1))

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield scripts.pop(0).model()

    museum.answers["/search"] = {"data": []}
    at_fake = replace(
        settings,
        wikidata_address=wikidata.base,
        commons_address=wikidata.base,
        wikipedia_address=wikipedia_at(wikidata.base),
        wikiart_address=wikiart.base,
    )
    with TestClient(create_app(at_fake, connect=connect)) as test_client:
        wait_for_initial_scan(test_client)
        mark_folders(test_client)
        only_sources(test_client, museum)
        for source in ("wikidata", "wikipedia"):
            test_client.put(f"/api/sources/{source}/enabled", json={"enabled": True})
        yield test_client


@pytest.fixture
def signac(client: TestClient) -> str:
    """The ID of the Signac, which Wikidata and Wikipedia have."""
    return artwork_id(client, "Paul Signac - La Rochelle.jpg")

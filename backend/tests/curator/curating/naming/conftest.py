"""Curating with a museum and Wikidata, by a model whose test found that it sees no
pictures, so that only titles and Artwall's own comparison can prove a match."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection
from support.client import wait_for_initial_scan
from support.curator_runs import stored
from support.fake_source import NOTHING, Museum
from support.fake_wikidata import (
    Wikidata,
    in_wikipedia,
    item_id,
    name,
    open_wikidata,
    text_value,
    wikipedia_at,
    work,
)
from support.naming import (
    ELSEWHERE,
    FILES,
    NIGHT_WATCH,
    SOURCE,
    Opened,
    a_work,
    add_source,
    set_up,
    show_work,
)
from support.paintings import as_file, brushwork
from support.scripted_model import Script


@pytest.fixture
def art_root(art_root: Path) -> Path:
    for number, file in enumerate(FILES):
        (art_root / file).write_bytes(as_file(brushwork(number)))
    return art_root


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    """With The Night Watch, which has number 1 at the Art Institute of Chicago, and its
    painter."""
    with open_wikidata() as wikidata:
        wikidata.items["Q5598"] = name("Rembrandt", nl="Rembrandt van Rijn")
        night_watch = work(
            {"en": "The Night Watch", "de": "Die Nachtwache"},
            description="painting by Rembrandt",
            P170=[item_id("Q5598")],
            P4610=[text_value("1")],
        )
        wikidata.items["Q219831"] = in_wikipedia(night_watch, nl="De Nachtwacht")
        yield wikidata


@pytest.fixture
def scripts() -> list[Script]:
    """The scripts of the coming tasks, which a test adds to."""
    return []


@pytest.fixture
def here(
    settings: Settings, scripts: list[Script], museum: Museum, wikidata: Wikidata
) -> Settings:
    stored(settings.data_dir, at_once=1)
    museum.answers["/search"] = NOTHING
    return replace(
        settings,
        wikidata_address=wikidata.base,
        commons_address=wikidata.base,
        wikipedia_address=wikipedia_at(wikidata.base),
    )


@pytest.fixture
def opened(here: Settings, scripts: list[Script]) -> Opened:
    """Opens Artwall with this data, also a second time."""

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield scripts.pop(0).model()

    @contextmanager
    def open_app() -> Iterator[TestClient]:
        with TestClient(create_app(here, connect=connect)) as client:
            wait_for_initial_scan(client)
            yield client

    return open_app


@pytest.fixture
def client(opened: Opened, museum: Museum) -> Iterator[TestClient]:
    with opened() as test_client:
        set_up(test_client, museum)
        yield test_client


@pytest.fixture
def source(client: TestClient, museum: Museum) -> None:
    """A museum of the user, which does not tell the language of its titles."""
    add_source(client, museum, SOURCE, ELSEWHERE, path="mine")
    museum.answers["/mine"] = NOTHING


@pytest.fixture
def night_watch(client: TestClient, museum: Museum) -> None:
    """What Chicago has of it, which only tells the English title."""
    museum.answers["/search"] = {"data": [a_work("The Night Watch", "Rembrandt")]}
    show_work(museum, NIGHT_WATCH)

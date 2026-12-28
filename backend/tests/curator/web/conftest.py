"""An app whose Curator can search the web for a work that its only source, a museum,
does not have."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import replace
from functools import cache
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.model.connection import Connection
from artwall.curator.model.store import ModelStore
from support.client import wait_for_initial_scan
from support.curator_runs import artwork_id, mark_folders, only_sources, seeing, stored
from support.fake_source import NOTHING, Museum
from support.fake_tavily import Tavily, tavily_page
from support.fake_websites import Websites
from support.paintings import as_file, brushwork
from support.scripted_model import Script
from support.web_curating import (
    ARTIST,
    ARTVEE,
    ARTVEE_PICTURE,
    FILE,
    SALON,
    SALON_PICTURE,
    TITLE,
)
from support.web_requests import connect as connect_web

SAME, OTHER = 7, 3


@cache
def painting(number: int) -> bytes:
    """Return a picture of a work, drawn once for all tests."""
    return as_file(brushwork(number).resize((640, 480)))


@pytest.fixture
def art_root(art_root: Path) -> Path:
    (art_root / "Seascapes" / FILE).write_bytes(as_file(brushwork(SAME)))
    return art_root


@pytest.fixture
def scripts() -> list[Script]:
    """The scripts of the coming tasks, which a test adds to."""
    return []


@pytest.fixture
def model(settings: Settings) -> ModelStore:
    """The stored model, whose test found that it sees pictures."""
    return seeing(stored(settings.data_dir, at_once=2))


@pytest.fixture
def client(
    settings: Settings,
    scripts: list[Script],
    model: ModelStore,
    museum: Museum,
    tavily: Tavily,
    websites: Websites,
) -> Iterator[TestClient]:
    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield scripts.pop(0).model()

    museum.answers["/search"] = NOTHING
    here = replace(settings, tavily_address=tavily.base)
    app = create_app(here, connect=connect, open_web=websites.open)
    with TestClient(app) as test_client:
        wait_for_initial_scan(test_client)
        mark_folders(test_client)
        only_sources(test_client, museum)
        connect_web(test_client)
        yield test_client


@pytest.fixture
def welle(client: TestClient) -> str:
    """The ID of the work that only the web has."""
    return artwork_id(client, FILE)


@pytest.fixture
def artvee(tavily: Tavily, websites: Websites) -> None:
    """A page with the picture of the work, whose caption has the title."""
    websites.add_picture(ARTVEE_PICTURE, painting(SAME))
    websites.add_picture("https://artvee.com/other.jpg", painting(OTHER))
    tavily.pages.append(
        tavily_page(
            ARTVEE,
            "Karl Hagemeister – Artvee",
            f"{ARTIST}, {TITLE}, painted in 1915. Waves roll to the shore. The sea is"
            " grey under a wide sky. Another work is Schilf im Wind.",
            ("https://artvee.com/other.jpg", "Schilf im Wind"),
            (ARTVEE_PICTURE, TITLE),
        )
    )


@pytest.fixture
def salon(tavily: Tavily, websites: Websites) -> None:
    """A page that shows the work without a caption."""
    websites.add_picture(SALON_PICTURE, painting(SAME))
    tavily.pages.append(
        tavily_page(
            SALON,
            "The Restless Sea",
            f"The Restless Sea by {ARTIST}. He painted it about 1910.",
            (SALON_PICTURE, ""),
        )
    )


@pytest.fixture
def another_picture(tavily: Tavily, websites: Websites) -> None:
    """A page with a picture in which Artwall does not recognize the work."""
    websites.add_picture(SALON_PICTURE, painting(OTHER))
    text = "The Restless Sea by Karl Hagemeister"
    page = tavily_page(SALON, "The Restless Sea", text, (SALON_PICTURE, ""))
    tavily.pages.append(page)

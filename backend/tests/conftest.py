"""Shared fixtures for Artwall's tests. Helpers that are not fixtures are in
support/."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.adding.alike import making
from artwall.app import create_app
from artwall.core.config import Settings
from artwall.lookup.sources.source import Limits
from artwall.scanning import changes
from support.client import ClientFactory, wait_for_initial_scan
from support.fake_searxng import SearXNG, open_searxng
from support.fake_source import Museum, open_museum
from support.fake_tavily import Tavily, open_tavily
from support.fake_websites import Websites
from support.fake_wikiart import WikiArt, open_wikiart
from support.files import make_image
from support.lookup_requests import NOWHERE


@pytest.fixture(autouse=True)
def isolate_curator_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep a developer's .env model connection out of isolated tests."""
    for name in (
        "CURATOR_MODEL_ADDRESS",
        "CURATOR_MODEL_NAME",
        "CURATOR_MODEL_API_KEY",
    ):
        # Empty values prevent load_dotenv from restoring the real .env values.
        monkeypatch.setenv(name, "")
    yield


@pytest.fixture(autouse=True)
def short_quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let automatic scans follow soon, because tests do not copy slowly."""
    monkeypatch.setattr(changes, "QUIET_SECONDS", 0.25)


@pytest.fixture(autouse=True)
def no_prints(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make no prints of the art, which starts with a hidden file in the art root. The
    tests of them ask for prints_at_once."""
    monkeypatch.setattr(making, "WAIT_SECONDS", 3600)


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    make_image(root / "Albums" / "Sunset_One.jpg", (190, 80, 45))
    make_image(root / "Albums" / "Nested" / "Blue-Ray.png", (35, 80, 160))
    make_image(root / "Albums" / "Dawn.jpg", (205, 120, 90))

    make_image(root / ".hidden.jpg", (1, 1, 1))
    make_image(root / ".private" / "secret.png", (2, 2, 2))
    make_image(root / "thumbnails" / "cached.jpg", (3, 3, 3))
    make_image(root / ".thumbnails" / "cached.png", (4, 4, 4))
    make_image(root / "Thumbs" / "cached.webp", (5, 5, 5))
    (root / "notes.txt").write_text("not an artwork", encoding="utf-8")
    return root


@pytest.fixture
def settings(art_root: Path, tmp_path: Path) -> Settings:
    return Settings(
        art_root=art_root,
        data_dir=tmp_path / "private-data",
        wikidata_address=NOWHERE,
        commons_address=NOWHERE,
        wikiart_address=NOWHERE,
        wikipedia_address=NOWHERE,
        rijksmuseum_address=NOWHERE,
        tavily_address=NOWHERE,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        wait_for_initial_scan(test_client)
        yield test_client


@pytest.fixture
def client_factory(settings: Settings) -> ClientFactory:
    """Build a client after a test has prepared its artwork and sidecars."""

    @contextmanager
    def factory() -> Iterator[TestClient]:
        with TestClient(create_app(settings)) as test_client:
            wait_for_initial_scan(test_client)
            yield test_client

    return factory


@pytest.fixture
def museum() -> Iterator[Museum]:
    """Run a museum API on this computer."""
    with open_museum() as museum:
        yield museum


@pytest.fixture
def wikiart() -> Iterator[WikiArt]:
    """Run WikiArt on this computer."""
    with open_wikiart() as wikiart:
        yield wikiart


@pytest.fixture
def tavily(monkeypatch: pytest.MonkeyPatch) -> Iterator[Tavily]:
    """Run Tavily on this computer, which no test waits for."""
    monkeypatch.setattr("artwall.lookup.web.tavily.LIMITS", Limits(6_000, 1))
    with open_tavily() as tavily:
        yield tavily


@pytest.fixture
def searxng(monkeypatch: pytest.MonkeyPatch) -> Iterator[SearXNG]:
    """Run a SearXNG on this computer, which no test waits for."""
    monkeypatch.setattr("artwall.lookup.web.searxng.LIMITS", Limits(6_000, 1))
    with open_searxng() as searxng:
        yield searxng


@pytest.fixture
def websites() -> Websites:
    """Websites without the web, for an app that opens them."""
    return Websites()

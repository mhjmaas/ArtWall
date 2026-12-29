"""An Artwall with four works of art and a photo, Wikidata with the painter of most of
them, and the Rijksmuseum. It has no model for the Curator."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.translating import runner, turns
from support.client import wait_for_initial_scan
from support.curator_runs import mark_folders
from support.fake_rijksmuseum import Rijksmuseum, open_rijksmuseum
from support.fake_wikidata import Wikidata, name, open_wikidata, wikipedia_at
from support.files import make_image
from support.sidecars import describe
from support.translating import BOSCH, BRIDGE, HARVEST, MILL, PHOTO, QUAY, Opened


@pytest.fixture(autouse=True)
def short_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ask a source that did not answer again soon, and look whether one is on."""
    monkeypatch.setattr(turns, "RETRY_SECONDS", (0.01, 0.01))
    monkeypatch.setattr(runner, "LOOK_SECONDS", 0.05)


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    for number, path in enumerate((HARVEST, MILL, BRIDGE, QUAY, PHOTO)):
        make_image(tmp_path / "art" / path, (40 * number, 90, 160))
    describe(tmp_path / "art", QUAY, artist="Hieronymus Bosch", language="en")
    return tmp_path / "art"


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    with open_wikidata() as wikidata:
        wikidata.items["Q5582"] = name("Vincent van Gogh", nl="Vincent Willem van Gogh")
        wikidata.items[BOSCH] = name("Hieronymus Bosch", nl="Jheronimus Bosch")
        yield wikidata


@pytest.fixture
def rijksmuseum() -> Iterator[Rijksmuseum]:
    with open_rijksmuseum() as museum:
        yield museum


@pytest.fixture
def here(settings: Settings, wikidata: Wikidata, rijksmuseum: Rijksmuseum) -> Settings:
    return replace(
        settings,
        wikidata_address=wikidata.base,
        commons_address=wikidata.base,
        wikipedia_address=wikipedia_at(wikidata.base),
        rijksmuseum_address=rijksmuseum.base,
    )


@pytest.fixture
def opened(here: Settings) -> Opened:
    @contextmanager
    def open_app() -> Iterator[TestClient]:
        with TestClient(create_app(here)) as client:
            wait_for_initial_scan(client)
            yield client

    return open_app


@pytest.fixture
def client(opened: Opened) -> Iterator[TestClient]:
    with opened() as test_client:
        mark_folders(test_client, {"Art": "art", "Photos": "other"})
        # No test but that of the pace waits for the turns of a source.
        for source in ("wikidata", "rijksmuseum"):
            answer = test_client.put(
                f"/api/sources/{source}",
                json={"per_minute": 6_000, "at_once": 1},
            )
            assert answer.status_code == 200, answer.text
        yield test_client

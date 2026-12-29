"""An app whose Curator looks a work up that its file calls by a wrong title, with
scripted models that see pictures."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.curating import gathering
from artwall.curator.model.connection import Connection
from artwall.curator.model.store import ModelStore
from support.by_artist import LONG_TITLE, RIGHT, WRONG_TITLE, give_sisleys
from support.client import rescan, wait_for_initial_scan
from support.curator_runs import artwork_id, mark_folders, only_sources, seeing, stored
from support.fake_rijksmuseum import Rijksmuseum, open_rijksmuseum
from support.fake_source import Answer, Museum
from support.fake_wikiart import WikiArt
from support.fake_wikidata import Wikidata, open_wikidata
from support.files import make_image
from support.lookup_requests import add_museum
from support.paintings import as_file, brushwork
from support.scripted_model import Script


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    folder = root / "Seascapes"
    folder.mkdir(parents=True)
    brushwork(RIGHT).save(folder / f"{WRONG_TITLE}.jpg")
    make_image(root / "By Artist" / "Plain.jpg", (20, 40, 120))
    make_image(root / "AI images" / "Prompt - neon cat.png", (250, 0, 250))
    make_image(root / "Family photos" / "IMG_0001.jpg", (200, 180, 160))
    return root


@pytest.fixture
def wikidata() -> Iterator[Wikidata]:
    """Run Wikidata on this computer, with 20 works by the artist."""
    with open_wikidata() as found:
        give_sisleys(found)
        yield found


@pytest.fixture
def rijksmuseum() -> Iterator[Rijksmuseum]:
    """Run the Rijksmuseum on this computer. It is off until a test switches it on."""
    with open_rijksmuseum() as found:
        yield found


@pytest.fixture
def scripts() -> list[Script]:
    """The scripts of the coming tasks, which a test adds to."""
    return []


@pytest.fixture
def model(settings: Settings) -> ModelStore:
    """The stored model, whose test found that it sees pictures."""
    return seeing(stored(settings.data_dir, at_once=1))


@pytest.fixture
def client(
    settings: Settings,
    scripts: list[Script],
    model: ModelStore,
    wikidata: Wikidata,
    wikiart: WikiArt,
    rijksmuseum: Rijksmuseum,
) -> Iterator[TestClient]:
    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield scripts.pop(0).model()

    here = replace(
        settings,
        wikidata_address=wikidata.base,
        commons_address=wikidata.base,
        wikiart_address=wikiart.base,
        rijksmuseum_address=rijksmuseum.base,
    )
    with TestClient(create_app(here, connect=connect)) as test_client:
        wait_for_initial_scan(test_client)
        mark_folders(test_client)
        only_sources(test_client)
        test_client.put("/api/sources/wikidata/enabled", json={"enabled": True})
        limits = {"per_minute": 6_000, "at_once": 3}
        changed = test_client.put("/api/sources/wikidata", json=limits)
        assert changed.status_code == 200, changed.text
        yield test_client


@pytest.fixture
def winter(client: TestClient) -> str:
    """The ID of the work with the wrong title."""
    return artwork_id(client, f"{WRONG_TITLE}.jpg")


@pytest.fixture
def nothing_to_go_by(monkeypatch: pytest.MonkeyPatch) -> None:
    """Artwall finds nothing to search for in the details and the file, so that the
    Curator does all of the searching. For tests of its tools and of what it saves."""
    monkeypatch.setattr(gathering, "searches_for", lambda _: [])
    monkeypatch.setattr(gathering, "artist_of", lambda _: None)


@pytest.fixture
def museum_only(client: TestClient, museum: Museum) -> Museum:
    """The museum as the only source, which has the picture of the right work."""
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    museum.answers["/pictures/right.jpg"] = Answer(as_file(brushwork(RIGHT)))
    add_museum(client, museum, per_minute=6_000)
    return museum


@pytest.fixture
def ibis(client: TestClient, art_root: Path) -> str:
    """The ID of a print whose file has more in its title than the sources."""
    file = art_root / "Seascapes" / f"John James Audubon - {LONG_TITLE}.jpg"
    brushwork(RIGHT).resize((800, 600)).save(file)
    rescan(client)
    return artwork_id(client, file.name)

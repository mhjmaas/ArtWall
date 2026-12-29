"""In which language the texts of a catalog count from before they had one."""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import rescan, wait_for_initial_scan
from support.edit_requests import USER, detail
from support.language_requests import speak
from support.recorded_catalog import (
    ART,
    LENT_OUT,
    MOON,
    SEA,
    SKY,
    TREES,
    put_back,
    recorded,
)
from support.work_texts import described, stored_texts, titled

# The last structure in which a work had one title, one description, and one text of
# notes.
ONE_TEXT = 20
FILE = {"type": "file"}
CURATOR = {"type": "curator"}


def source(name: str, link: str | None = None) -> dict[str, str]:
    told = {"type": "source", "name": name}
    return told if link is None else {**told, "link": link}


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    shutil.copytree(ART, tmp_path / "art")
    return Settings(art_root=tmp_path / "art", data_dir=tmp_path / "data")


@pytest.fixture
def old(settings: Settings) -> Iterator[sqlite3.Connection]:
    """A catalog of that structure, to change before Artwall starts on it."""
    put_back(ONE_TEXT, settings.data_dir)
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        yield connection


def described_as(
    old: sqlite3.Connection,
    path: str,
    origins: dict[str, dict[str, str]] | None = None,
    **values: Any,
) -> None:
    """Give a work values, as that Artwall stored them, with a title of its own."""
    values.setdefault("title_from_name", 0)
    values["origins"] = json.dumps({"fields": origins} if origins else {})
    columns = ", ".join(f"{name} = ?" for name in values)
    for table in ("artworks", "missing_artworks"):
        old.execute(
            f"UPDATE {table} SET {columns} WHERE relative_path = ?",
            (*values.values(), path),
        )
    old.commit()


@pytest.mark.parametrize("structure", [one for one in recorded() if one >= ONE_TEXT])
def test_a_recorded_catalog_has_its_texts_in_both_languages(
    settings: Settings, structure: int
) -> None:
    put_back(structure, settings.data_dir)
    with TestClient(create_app(settings)) as client:
        speak(client, "nl")
        sea = detail(client, SEA)
        has_dutch = structure > ONE_TEXT
        in_dutch = ("Zee", None) if has_dutch else ("Zeegezicht", "Ships that leave.")
        assert (sea["title"], sea["description"]) == in_dutch


WIKIPEDIA = "https://{}.wikipedia.org/wiki/Bosch"


@pytest.mark.parametrize("from_name", [0, 1])
@pytest.mark.parametrize("path", [SEA, LENT_OUT], ids=["a work", "a missing work"])
@pytest.mark.parametrize(
    ("origin", "language"),
    [
        (USER, "und"),
        (CURATOR, "en"),
        ({**source("Wikipedia", WIKIPEDIA.format("nl")), "type": "curator"}, "en"),
        (source("Wikidata"), "en"),
        (source("WikiArt", "https://www.wikiart.org/en/bosch/boats"), "en"),
        (source("The museum", "https://www.metmuseum.org/art/1"), "en"),
        (source("Wikipedia", WIKIPEDIA.format("en")), "en"),
        (source("Wikipedia", WIKIPEDIA.format("nl")), "nl"),
        (source("Wikipedia", WIKIPEDIA.format("de")), "de"),
        (source("Rijksmuseum", "https://www.rijksmuseum.nl/nl/1"), "und"),
        (source("artvee.com", "https://artvee.com/dl/boats"), "und"),
        (source("My museum"), "und"),
    ],
)
def test_each_text_gets_the_language_that_it_most_likely_has(
    settings: Settings,
    old: sqlite3.Connection,
    path: str,
    origin: dict[str, str],
    language: str,
    from_name: int,
) -> None:
    """A title that was filled in kept the mark that it was only the name of a file, so
    that tells nothing."""
    given = {"title": origin, "description": origin}
    described_as(
        old,
        path,
        given,
        title="Boats",
        description="Many boats.",
        title_from_name=from_name,
    )

    with TestClient(create_app(settings)) as client:
        assert titled(client, path) == {language: "Boats"}
        assert described(client, path) == {language: "Many boats."}
        assert not stored_texts(client, "title", path)[language].from_name
        # A scan that is asked for during the first one is that one, which can have looked
        # through the folder already.
        wait_for_initial_scan(client)
        shutil.copy(MOON, _made(settings.art_root / LENT_OUT))
        rescan(client)
        work = detail(client, path)
        assert (work["title"], work["description"]) == ("Boats", "Many boats.")
        assert work["origins"]["title"] == work["origins"]["description"] == origin


def _made(path: Path) -> Path:
    path.parent.mkdir(exist_ok=True)
    return path


def test_the_curators_notes_and_reasons_are_in_english(
    settings: Settings, old: sqlite3.Connection
) -> None:
    no_style = {"code": "no-style-fits", "values": {"why": "It is a photo."}}
    silent = {"code": "sources-silent", "values": {"sources": ["Wikidata"]}}
    result = {
        "source_id": "wikidata",
        "source": "Wikidata",
        "title": "Trees",
        "artist": None,
        "year": None,
        "style": None,
        "description": None,
        "tags": [],
        "picture": None,
        "link": None,
        "why": "Other trees",
    }
    described_as(
        old,
        TREES,
        curators_notes="Nothing clear.",
        artwalls_notes=json.dumps([silent, no_style]),
        curator_candidates=json.dumps([result, {**result, "why": ""}]),
    )

    with TestClient(create_app(settings)) as client:
        assert {
            language: one.text
            for language, one in stored_texts(client, "notes", TREES).items()
        } == {"en": "Nothing clear."}
        for language in ("en", "nl"):
            speak(client, language)
            work = detail(client, TREES)
            assert work["curators_notes"] == "Nothing clear."
            assert work["artwalls_notes"] == [silent, no_style]
            whys = [one["why"] for one in work["curator_candidates"]]
            assert whys == ["Other trees", ""]


def test_what_a_user_emptied_stays_empty(
    settings: Settings, old: sqlite3.Connection
) -> None:
    """Also a title that was emptied for the name of the file."""
    described_as(old, SKY, {"description": USER}, description=None)
    described_as(old, TREES, {"title": USER}, title="Trees", title_from_name=1)

    with TestClient(create_app(settings)) as client:
        sky, trees = detail(client, SKY), detail(client, TREES)
        assert (sky["description"], sky["origins"]["description"]) == (None, USER)
        assert described(client, SKY) == {"en": ""}
        assert (trees["title"], trees["origins"]["title"]) == ("Trees", USER)
        assert titled(client, TREES) == {"en": "", "und": "Trees"}
        assert stored_texts(client, "title", TREES)["und"].from_name is True


@pytest.mark.parametrize("from_name", [0, 1])
def test_the_name_of_a_file_is_known_to_be_one(
    settings: Settings, old: sqlite3.Connection, from_name: int
) -> None:
    """Unlike a title that a sidecar or the picture told."""
    described_as(old, TREES, title="Trees", title_from_name=from_name)

    with TestClient(create_app(settings)) as client:
        assert titled(client, TREES) == {"und": "Trees"}
        title = stored_texts(client, "title", TREES)["und"]
        assert title.from_name == bool(from_name)
        assert detail(client, TREES)["origins"]["title"] == FILE

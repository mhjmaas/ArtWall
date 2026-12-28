"""What becomes of the artists of a catalog in which they were only text on each work."""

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
from support.artist_names import artists, by_user, groups, stored_names
from support.client import rescan
from support.edit_requests import detail
from support.list_requests import saved_search, total
from support.recorded_catalog import ART, LENT_OUT, MOON, SEA, SKY, TREES, put_back

# The last structure in which an artist was text.
TEXT_ON_WORKS = 19
USER = {"type": "user"}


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
    put_back(TEXT_ON_WORKS, settings.data_dir)
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        yield connection
        connection.commit()


def made_by(
    old: sqlite3.Connection,
    path: str,
    artist: str | None,
    origin: dict[str, str] | None = None,
) -> None:
    """Give a work its artist, as that Artwall stored it."""
    for table in ("artworks", "missing_artworks"):
        old.execute(
            f"UPDATE {table} SET artist = ?, artist_key = ?, origins = ?,"
            " search_text = 'title' || char(10) || ? WHERE relative_path = ?",
            (
                artist,
                (artist or "").lower(),
                json.dumps({"fields": {"artist": origin}} if origin else {}),
                (artist or "").lower(),
                path,
            ),
        )
    old.commit()


def searching(old: sqlite3.Connection, name: str, *values: str) -> None:
    old.execute(
        "INSERT INTO saved_searches (name, artists) VALUES (?, ?)",
        (name, json.dumps(values)),
    )
    old.commit()


def test_every_work_and_saved_search_keeps_its_artist(
    settings: Settings, old: sqlite3.Connection
) -> None:
    """Also a missing work, and a search for an artist whom no work has."""
    made_by(old, SEA, "Jan Asselijn", source("Rijksmuseum"))
    made_by(old, TREES, "Asselijn, Jan")
    made_by(old, SKY, None, USER)
    made_by(old, LENT_OUT, "Ánna Moon", USER)
    searching(old, "Some", "jan asselijn", "Gone Artist", "~none", "~~Artist unknown")
    with TestClient(create_app(settings)) as client:
        rescan(client)
        assert artists(client) == {"Asselijn, Jan": 1, "Jan Asselijn": 1, None: 1}
        cleared = detail(client, SKY)
        assert (cleared["artist"], cleared["origins"]["artist"]) == (None, USER)
        assert detail(client, SEA)["origins"]["artist"] == source("Rijksmuseum")
        assert saved_search(client, "Some")["artists"] == [
            "Jan Asselijn",
            "Gone Artist",
            "~none",
            "~~Artist unknown",
        ]
        assert total(client, collection="saved-search:Some") == 2
        assert total(client, q="asselijn") == 2
        assert total(client, q="title jan") == 2
        assert total(client, title="asselijn") == 0
        shutil.copy(MOON, settings.art_root / "Moon.png")
        rescan(client)
        assert detail(client, "Moon.png")["artist"] == "Ánna Moon"
        assert total(client, q="anna") == 1


@pytest.mark.parametrize(
    ("works", "name", "gave"),
    [
        # The most used spelling, and the user's before that.
        (
            [("JAN STEEN", None), ("Jan Steen", None), ("Jan Steen", None)],
            *["Jan Steen", "file"],
        ),
        (
            [("jan Steen", USER), ("Jan Steen", None), ("Jan Steen", None)],
            *["jan Steen", "user"],
        ),
    ],
)
def test_names_that_only_differ_in_capitals_become_one(
    settings: Settings,
    old: sqlite3.Connection,
    works: list[tuple[str, Any]],
    name: str,
    gave: str,
) -> None:
    for path, (artist, origin) in zip((SEA, TREES, SKY), works, strict=True):
        made_by(old, path, artist, origin)
    made_by(old, LENT_OUT, "Jan  steen")
    with TestClient(create_app(settings)) as client:
        rescan(client)
        assert artists(client) == {name: 3}
        assert groups(client) == [(name, 3)]
        assert stored_names(client) == [{"und": (name, gave)}]
        shutil.copy(MOON, settings.art_root / "Moon.png")
        rescan(client)
        assert artists(client) == {name: 4}


@pytest.mark.parametrize(
    ("origin", "language"),
    [
        (source("Wikidata", "https://www.wikidata.org/wiki/Q1"), "en"),
        (source("WikiArt"), "en"),
        (source("Art Institute of Chicago"), "en"),
        (source("Renamed", "https://www.metmuseum.org/art/collection/search/1"), "en"),
        (source("Renamed", "https://clevelandart.org/art/1"), "en"),
        (source("Rijksmuseum", "https://id.rijksmuseum.nl/1"), "und"),
        (source("Wikipedia", "https://nl.wikipedia.org/wiki/Jan_Steen"), "und"),
        (source("Odd", "https://[broken"), "und"),
        ({"type": "curator"}, "und"),
    ],
)
def test_a_name_that_an_english_source_gave_to_one_work_is_english(
    settings: Settings,
    old: sqlite3.Connection,
    origin: dict[str, str],
    language: str,
) -> None:
    """It is still the user's, when they typed it for another work."""
    made_by(old, SEA, "Jan Steen", USER)
    made_by(old, TREES, "Jan Steen", origin)
    made_by(old, SKY, "Klee", origin)
    made_by(old, LENT_OUT, None)
    with TestClient(create_app(settings)) as client:
        rescan(client)
        assert stored_names(client) == [
            {language: ("Klee", origin["type"])},
            {language: by_user("Jan Steen")},
        ]

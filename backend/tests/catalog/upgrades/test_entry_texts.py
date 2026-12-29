"""What becomes of the names and sentences of a catalog from before each had a
language."""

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
from support.client import rescan
from support.edit_requests import detail
from support.language_requests import speak
from support.list_requests import add, entry, lists, names, saved_search
from support.recorded_catalog import (
    ART,
    LENT_OUT,
    MOON,
    SEA,
    SKY,
    put_back,
    recorded,
)

# The last structure in which an entry had one name.
ONE_NAME = 18


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    shutil.copytree(ART, tmp_path / "art")
    return Settings(art_root=tmp_path / "art", data_dir=tmp_path / "data")


@pytest.fixture
def old(settings: Settings) -> Iterator[sqlite3.Connection]:
    """A catalog of that structure, to change before Artwall starts on it."""
    put_back(ONE_NAME, settings.data_dir)
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        yield connection


def test_starter_entries_get_their_dutch_unless_a_user_changed_them(
    settings: Settings, old: sqlite3.Connection
) -> None:
    old.executescript(
        """
        UPDATE list_entries SET name = 'Quays', name_key = 'quays', by_user = 1
            WHERE name = 'harbour';
        UPDATE list_entries SET description = 'Mine.', by_user = 1
            WHERE name = 'winter';
        UPDATE list_entries SET description = '', by_user = 1 WHERE name = 'autumn';
        """
    )
    old.commit()
    with TestClient(create_app(settings)) as client:
        rescan(client)
        english = lists(client)

        speak(client, "nl")

        found = lists(client)
        # It keeps its name in both, and what it says is in no language that is known.
        quays = entry(found, "tags", "Quays")
        assert quays == entry(english, "tags", "Quays")
        assert "haven" not in names(found, "tags")
        assert entry(found, "tags", "winter")["description"] == "Mine."
        assert entry(found, "tags", "herfst")["description"] == ""
        assert entry(found, "tags", "landschap")["description"].endswith(".")
        assert entry(found, "styles", "Barok")["description"].startswith("Dramatisch")
        # What a user named themselves shows as it is.
        assert {"Dusk", "Clouds"} <= set(names(found, "tags"))
        assert "New name" in names(found, "collections")

        speak(client, "en")
        assert lists(client) == english


def test_an_own_tag_with_the_dutch_name_stays_beside_the_starter_entry(
    settings: Settings, old: sqlite3.Connection
) -> None:
    """Each work, also a missing one, and each saved search keeps the one that it
    has."""
    [harbour] = old.execute(
        "SELECT id FROM list_entries WHERE name = 'harbour'"
    ).fetchone()
    own = old.execute(
        "INSERT INTO list_entries (list_name, name_key, name, description,"
        " curator_may_use, from_files, by_user, listed)"
        " VALUES ('tag', 'haven', 'Haven', '', 1, 0, 1, 1)"
    ).lastrowid
    for path, entry_id in ((SEA, harbour), (SKY, own), (LENT_OUT, own)):
        old.execute(
            "INSERT INTO artwork_entries SELECT number, ?, 0, 50, NULL FROM ("
            "SELECT number, relative_path FROM artworks"
            " UNION SELECT number, relative_path FROM missing_artworks)"
            " WHERE relative_path = ?",
            (entry_id, path),
        )
    old.execute(
        "INSERT INTO saved_searches (name, tags) VALUES ('Own', ?)",
        (json.dumps([own]),),
    )
    old.commit()

    with TestClient(create_app(settings)) as client:
        rescan(client)
        speak(client, "nl")
        found = names(lists(client), "tags")
        assert [one for one in found if one.lower() == "haven"] == ["Haven", "haven"]
        shutil.copy(MOON, settings.art_root / "Moon.png")
        rescan(client)
        searched = client.get("/api/art", params={"collection": "saved-search:Own"})
        paths = {one["relative_path"] for one in searched.json()["items"]}
        assert paths == {SKY, "Moon.png"}

        speak(client, "en")
        assert "harbour" in detail(client, SEA)["tags"]
        for path in (SKY, "Moon.png"):
            assert "Haven" in detail(client, path)["tags"]
        # Its name is that of the other one in Dutch.
        assert saved_search(client, "Own")["tags"] == [f"Haven~{own}"]


def test_the_id_of_a_removed_entry_is_not_used_again(
    settings: Settings, old: sqlite3.Connection
) -> None:
    last = old.execute("SELECT max(seq) FROM sqlite_sequence").fetchone()[0]
    old.execute("DELETE FROM list_entries WHERE id = ?", (last,))
    old.commit()
    with TestClient(create_app(settings)) as client:
        rescan(client)
        add(client, "tags", "Kites")
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        [kites] = connection.execute(
            "SELECT id FROM list_entries WHERE name = 'Kites'"
        ).fetchone()
    assert kites > last


def told(client: TestClient) -> dict[str, Any]:
    """All that a user sees of names."""
    options = client.get("/api/art/options").json()
    works = client.get("/api/art").json()["items"]
    return {
        "lists": lists(client),
        "options": {**options, "snapshot": None},
        "works": [client.get(f"/api/art/{one['id']}").json() for one in works],
        "groups": [
            client.get("/api/art/sections", params={"group": by}).json()["sections"]
            for by in ("artist", "style", "tag", "collection")
        ],
        "searches": client.get("/api/saved-searches").json(),
    }


@pytest.mark.parametrize("structure", recorded())
def test_every_catalog_is_the_same_in_english_after_a_switch_and_back(
    settings: Settings, structure: int
) -> None:
    put_back(structure, settings.data_dir)
    with TestClient(create_app(settings)) as client:
        rescan(client)
        english = told(client)
        speak(client, "nl")
        dutch = told(client)
        assert len(dutch["works"]) == len(english["works"])
        assert "haven" in names(dutch["lists"], "tags")
        speak(client, "en")
        assert told(client) == english

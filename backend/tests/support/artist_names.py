"""Test helpers for artists, who have a name for each language."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.origins import USER, Origin
from artwall.artworks.texts import Text, with_text
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.snapshot import advance_snapshot

WIKIDATA = Origin("source", "Wikidata", "https://www.wikidata.org/wiki/Q1")


@contextmanager
def catalog_of(client: TestClient) -> Iterator[sqlite3.Connection]:
    """Open the catalog itself, for what no request does or tells yet."""
    path = client.app.state.settings.data_dir / "catalog.sqlite3"  # type: ignore
    with closing(sqlite3.connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        yield connection
        connection.commit()


def call_artist(
    client: TestClient, artist: str, origin: Origin = WIKIDATA, **names: str
) -> None:
    """Give the artist who shows under a name another one in some languages."""
    with catalog_of(client) as connection:
        [entry_id] = connection.execute(
            "SELECT id FROM list_entries WHERE list_name = 'artist' AND name = ?",
            (artist,),
        ).fetchone()
        known = read_texts(connection, [entry_id])[entry_id].names
        for language, name in names.items():
            known = with_text(known, language, Text(name, origin))
        replace_texts(connection, entry_id, EntryTexts(known))
        advance_snapshot(connection)


def stored_names(client: TestClient) -> list[dict[str, tuple[str, str]]]:
    """Return the names of every artist that the catalog keeps, by language, each with
    who gave it, in the order in which they were added."""
    found: dict[int, dict[str, tuple[str, str]]] = {}
    with catalog_of(client) as connection:
        for entry_id, language, text, origin in connection.execute(
            "SELECT entry_id, language, text, origin FROM entry_texts"
            " JOIN list_entries ON id = entry_id WHERE list_name = 'artist'"
            " ORDER BY entry_id, language"
        ):
            by = json.loads(origin)["type"]
            found.setdefault(entry_id, {})[language] = (text, by)
    return list(found.values())


def artists(client: TestClient) -> dict[str | None, int]:
    """Return the artists among the filters, with their number of works."""
    options = client.get("/api/art/options").json()["artists"]
    assert len({one["name"] for one in options}) == len(options)
    return {one["name"]: one["count"] for one in options}


def groups(client: TestClient, **filters: Any) -> list[tuple[str | None, int]]:
    """Return the groups of the wall by artist, in their order."""
    params = {"group": "artist", **filters}
    answer = client.get("/api/art/sections", params=params).json()
    return [(one["name"], one["count"]) for one in answer["sections"]]


def by_user(name: str) -> tuple[str, str]:
    """Return what stored_names tells of a name that a user gave."""
    return name, USER.type

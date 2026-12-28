"""Test helpers for artists, who have a name for each language."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import USER, Origin
from artwall.artworks.texts import Text, with_text
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.saving.curation import Curation
from artwall.catalog.snapshot import advance_snapshot
from support.edit_requests import detail
from support.language_requests import speak

WIKIDATA = Origin("source", "Wikidata", "https://www.wikidata.org/wiki/Q1")
RIJKSMUSEUM = Origin("source", "Rijksmuseum", "https://id.rijksmuseum.nl/1")


@contextmanager
def catalog_of(client: TestClient) -> Iterator[sqlite3.Connection]:
    """Open the catalog itself, for what no request does or tells yet."""
    # The type of a test client does not tell which app it has.
    settings = client.app.state.settings  # type: ignore[attr-defined]
    path = settings.data_dir / "catalog.sqlite3"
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


def forget_the_language(client: TestClient, artist: str) -> None:
    """Have the name of an artist be one from before Artwall kept languages."""
    with catalog_of(client) as connection:
        connection.execute(
            "UPDATE entry_texts SET language = 'und' WHERE text = ?", (artist,)
        )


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


def in_dutch(client: TestClient) -> dict[str | None, int]:
    speak(client, "nl")
    found = artists(client)
    speak(client, "en")
    return found


def groups(client: TestClient, **filters: Any) -> list[tuple[str | None, int]]:
    """Return the groups of the wall by artist, in their order."""
    params = {"group": "artist", **filters}
    answer = client.get("/api/art/sections", params=params).json()
    return [(one["name"], one["count"]) for one in answer["sections"]]


def by_user(name: str) -> tuple[str, str]:
    """Return what stored_names tells of a name that a user gave."""
    return name, USER.type


def told_by_wikidata(number: int, certain: bool = True, **names: str) -> ToldArtist:
    """Return what Wikidata tells about the artist with this number, by a match that is
    one work of theirs."""
    link = f"https://www.wikidata.org/wiki/Q{number}00"
    origin = Origin("source", "Wikidata", link)
    return ToldArtist(names, origin, f"Q{number}", certain)


def from_museum(certain: bool = True, **names: str) -> ToldArtist:
    """Return what a source without IDs tells."""
    return ToldArtist(names, RIJKSMUSEUM, None, certain)


def match_artist(
    client: TestClient, path: str, told: ToldArtist, artist_as: str | None = None
) -> str:
    """Let the Curator match a work, and return the name of its artist that shows. Where
    the Curator chose an artist of the art, that is told as artist_as."""
    name = artist_as or next(iter(told.names.values()))
    found = Curation(
        "curated",
        "Found it.",
        fields={"artist": (name, told.origin)},
        match_not_confirmed=not told.is_certain,
        artist=told,
    )
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client, path)["id"], found)
    shown: str = detail(client, path)["artist"]
    return shown


def curate_artist(client: TestClient, path: str, artist: str, origin: Origin) -> str:
    """Let the Curator save the artist of a work, and return the name that shows."""
    found = Curation("curated", "Found it.", fields={"artist": (artist, origin)})
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client, path)["id"], found)
    shown: str = detail(client, path)["artist"]
    return shown

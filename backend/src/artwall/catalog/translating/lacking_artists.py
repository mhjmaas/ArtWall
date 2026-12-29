"""Which artists lack a name in a language."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Sequence
from typing import NamedTuple

from artwall.artworks.artists.names import is_nobody
from artwall.artworks.artists.one_artist import is_users
from artwall.artworks.search_text import name_key
from artwall.artworks.texts import Texts, is_missing, text_to_show
from artwall.catalog.codec import ARTWORK_TABLES
from artwall.catalog.lists.texts import read_texts
from artwall.catalog.translating.again import (
    NOTHING,
    PartsOfEntries,
    entry_as_lacking,
)
from artwall.languages.offered import NOT_KNOWN


class LackingArtist(NamedTuple):
    """An artist without a name in a language."""

    name: str
    """The one that shows in that language."""
    was_asked: bool
    """A source was asked for this very name in the language before."""


def lacking_artists(
    connection: sqlite3.Connection,
    language: str,
    among: Collection[int] | None = None,
    *,
    again: PartsOfEntries = NOTHING,
) -> dict[int, LackingArtist]:
    """Return the artists who have no name in a language, by their IDs, of all or among
    some, and those whose name is to be made again.

    A name that a user typed before Artwall kept languages goes on to show in each of
    them, and one whose language is not known counts as English."""
    which = "" if among is None else " AND id IN (SELECT value FROM json_each(:among))"
    candidates = [
        artist_id
        for (artist_id,) in connection.execute(
            "SELECT id FROM list_entries WHERE list_name = 'artist'"
            f"{which} AND (NOT EXISTS (SELECT 1 FROM entry_texts"
            " WHERE entry_id = id AND part = 'name' AND language = :language"
            " AND NOT outdated) OR id IN (SELECT value FROM json_each(:again)))",
            {
                "again": json.dumps(list(again)),
                "language": language,
                "among": None if among is None else json.dumps(list(among)),
            },
        )
    ]
    texts = {
        artist_id: entry_as_lacking(one, language, again.get(artist_id, ()))
        for artist_id, one in read_texts(connection, candidates).items()
    }
    asked = _artists_asked(connection, candidates, language)
    lacking = {
        artist_id: LackingArtist(name, (artist_id, name_key(name)) in asked)
        for artist_id, one in texts.items()
        if _lacks_name(one.names, language)
        and not is_nobody(name := text_to_show(one.names, language))
    }
    typed = _typed_by_users(
        connection, [one for one in lacking if NOT_KNOWN in texts[one].names]
    )
    return {one: artist for one, artist in lacking.items() if one not in typed}


def _lacks_name(names: Texts, language: str) -> bool:
    return is_missing(names, language) and not is_users(names.get(NOT_KNOWN))


def _artists_asked(
    connection: sqlite3.Connection, artists: Sequence[int], language: str
) -> set[tuple[int, str]]:
    return {
        (entry_id, key)
        for entry_id, key in connection.execute(
            "SELECT entry_id, name_key FROM artists_asked WHERE language = ?"
            " AND entry_id IN (SELECT value FROM json_each(?))",
            (language, json.dumps(artists)),
        )
    }


def _typed_by_users(connection: sqlite3.Connection, artists: Sequence[int]) -> set[int]:
    """Return those of the artists whom a user filled in for a work. In an older
    catalog, only the work tells that."""
    of_works = " UNION ".join(
        f"SELECT artist_id FROM {table}"
        " WHERE artist_id IN (SELECT value FROM json_each(:artists))"
        " AND json_extract(origins, '$.fields.artist.type') = 'user'"
        for table in ARTWORK_TABLES
    )
    found = connection.execute(of_works, {"artists": json.dumps(artists)})
    return {artist_id for (artist_id,) in found}

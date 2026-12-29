"""An artist as the catalog has them, with every name, and making two of them one."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from artwall.artworks.artists.one_artist import (
    Names,
    keys_given,
    names_given,
    with_name_typed,
)
from artwall.artworks.search_text import name_key
from artwall.catalog.lists.artists.entries import is_typed
from artwall.catalog.lists.changes import remember_lost
from artwall.catalog.lists.ids import go_on_as
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.texts.language import shown_language


@dataclass(frozen=True)
class StoredArtist:
    """An artist with the name that shows and those in every language."""

    id: int
    shown: str
    wikidata_id: str | None
    names: Names
    keys: set[str]
    """Those of the names that count to tell who it is, also of the ones from before."""


def read_artist(connection: sqlite3.Connection, artist_id: int) -> StoredArtist:
    """Return an artist. When a user filled them in for a work, one of the names is the
    user's, also in a catalog from before Artwall kept that."""
    shown, wikidata_id = connection.execute(
        "SELECT name, wikidata_id FROM list_entries WHERE id = ?", (artist_id,)
    ).fetchone()
    names = read_texts(connection, [artist_id])[artist_id].names
    if is_typed(connection, artist_id):
        names = with_name_typed(names, shown_language(connection))
    earlier = connection.execute(
        "SELECT name_key FROM earlier_names WHERE entry_id = ?", (artist_id,)
    )
    keys = keys_given(names) | {key for (key,) in earlier}
    return StoredArtist(artist_id, shown, wikidata_id, names, keys)


def make_one(
    connection: sqlite3.Connection,
    stays: StoredArtist,
    goes: StoredArtist,
    names: Names,
) -> StoredArtist:
    """Let an artist go on as another one, for every work, also a missing one, and every
    saved search. Return the one who stays, with these names."""
    go_on_as(connection, goes.id, stays.id)
    wikidata_id = stays.wikidata_id or goes.wikidata_id
    before = [*names_given(stays.names), *names_given(goes.names)]
    return store_artist(connection, stays.id, names, wikidata_id, before)


def store_artist(
    connection: sqlite3.Connection,
    artist_id: int,
    names: Names,
    wikidata_id: str | None,
    before: Iterable[str],
) -> StoredArtist:
    """Store what is known about an artist, who goes on to be found by the names from
    before that they have in no language any more."""
    replace_texts(connection, artist_id, EntryTexts(names))
    connection.execute(
        "UPDATE list_entries SET wikidata_id = ? WHERE id = ?", (wikidata_id, artist_id)
    )
    after = (one.text for one in names.values())
    remember_lost(connection, "artist", before, after, artist_id)
    return read_artist(connection, artist_id)


def are_two(one: str | None, other: str | None) -> bool:
    """Tell whether Wikidata knows that two artists are two people."""
    return one is not None and other is not None and one != other


def each_once(showed: Sequence[str], shows: str) -> tuple[str, ...]:
    """Return the names that showed, each once and the one that shows now first, or none
    when they were all the same."""
    names = {name_key(name): name for name in reversed(showed)}
    first = names.pop(name_key(shows), None)
    others = tuple(reversed(names.values()))
    every = others if first is None else (first, *others)
    return every if len(every) > 1 else ()

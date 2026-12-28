"""Keeping what a source tells about the artist of a work, and making two artists one when
it shows that they are the same.

A wrong combination cannot be undone, so only a source shows it: by the ID of the artist
in Wikidata, or by having exactly the name of the other one for the artist too. That two
artists have the same name shows nothing.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import NamedTuple

from artwall.artworks.artist_names import tell_apart
from artwall.artworks.one_artist import (
    Names,
    is_told_artist,
    keys_given,
    names_given,
    names_of_one,
    typed_apart,
    with_name_typed,
    with_names_told,
)
from artwall.artworks.origins import Origin, origin_from
from artwall.artworks.search_text import name_key
from artwall.artworks.texts import Text
from artwall.artworks.told_artist import ToldArtist
from artwall.catalog.lists.artists import forget_unused_artists, is_typed
from artwall.catalog.lists.changes import remember_lost
from artwall.catalog.lists.ids import find_entries, go_on_as, insert_entry
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.texts.language import shown_language


class Settled(NamedTuple):
    """The artist of a work, after what a source told about them was kept."""

    name: str
    """The one that shows."""
    one_now: tuple[str, ...] = ()
    """The names that showed of the artists who became one, the one that stays first.
    Empty when a user sees no difference."""


@dataclass(frozen=True)
class _Artist:
    id: int
    shown: str
    wikidata_id: str | None
    names: Names
    keys: set[str]
    """Those of the names that count to tell who it is, also of the ones from before."""


def settle_artist(
    connection: sqlite3.Connection,
    artwork_id: str,
    name: str,
    told: ToldArtist,
    *,
    chosen_by_user: bool = False,
) -> Settled:
    """Keep the names of a source for the artist of a work, which was just saved with
    this name, and make everybody who turns out to be the same artist one with them.

    The source tells about that artist only when it has one of their names, or when they
    have the same ID, and not when another name says that it is his father or son. When it
    gave the work its artist, but the one who has the name is somebody else in Wikidata,
    or has it only from the Curator, the work gets an artist of its own.

    Where two who become one both have a name in a language, that of the artist whom a
    user just chose stays, and otherwise that of the one who was there first."""
    artist, gave_the_artist = _artist_of_work(connection, artwork_id, told.origin)
    is_another = _are_two(artist.wikidata_id, told.wikidata_id)
    if is_another and not told.is_certain:
        return Settled(artist.shown)
    is_the_same = is_told_artist(artist.keys, told) or (
        told.is_certain and _has_id(artist, told.wikidata_id)
    )
    if is_another or not is_the_same:
        is_its_name = name_key(name) in _keys_of(told.names.values())
        if not gave_the_artist or not (is_another or is_its_name):
            return Settled(artist.shown)
        artist = _with_artist_of_its_own(connection, artwork_id, artist, told)
    elif _is_in_doubt(artist, told):
        return Settled(artist.shown)
    showed = [artist.shown]
    others = _others_who_are_the_same(connection, artist, told)
    artist = _learned(connection, artist, told, gave_the_artist=gave_the_artist)
    for one in others:
        other = _read(connection, one)
        if _are_two(artist.wikidata_id, other.wikidata_id) or typed_apart(
            artist.names, other.names
        ):
            continue
        is_first = chosen_by_user or artist.id < other.id
        stays, goes = (artist, other) if is_first else (other, artist)
        artist = _made_one(connection, stays, goes)
        showed.append(other.shown)
    return Settled(artist.shown, _each_once(showed, artist.shown))


def _is_in_doubt(artist: _Artist, told: ToldArtist) -> bool:
    """Tell whether an artist can be of the family of the one whom a source tells about,
    unless they have the same ID or this source gave the artist."""
    came_from_it = any(one.origin == told.origin for one in artist.names.values())
    if came_from_it or _has_id(artist, told.wikidata_id):
        return False
    return tell_apart(names_given(artist.names), told.names.values())


def _artist_of_work(
    connection: sqlite3.Connection, artwork_id: str, origin: Origin
) -> tuple[_Artist, bool]:
    """Return the artist of a work, and whether that comes from this origin."""
    artist_id, given_by = connection.execute(
        "SELECT artist_id, json_extract(origins, '$.fields.artist') FROM artworks"
        " WHERE id = ?",
        (artwork_id,),
    ).fetchone()
    gave = given_by is not None and origin_from(given_by) == origin
    return _read(connection, artist_id), gave


def _read(connection: sqlite3.Connection, artist_id: int) -> _Artist:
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
    return _Artist(artist_id, shown, wikidata_id, names, keys)


def _with_artist_of_its_own(
    connection: sqlite3.Connection, artwork_id: str, before: _Artist, told: ToldArtist
) -> _Artist:
    """Give a work a new artist, who has the name that the source shows, and return
    them."""
    language, name = next(iter(told.names.items()))
    texts = EntryTexts({language: Text(name, told.origin)})
    artist_id = insert_entry(connection, "artist", texts, listed=False)
    connection.execute(
        "UPDATE artworks SET artist_id = ? WHERE id = ?", (artist_id, artwork_id)
    )
    forget_unused_artists(connection, [before.id])
    return _read(connection, artist_id)


def _others_who_are_the_same(
    connection: sqlite3.Connection, artist: _Artist, told: ToldArtist
) -> list[int]:
    """Return the other artists who are the same one by what the source tells.

    A name shows that only when the artist did not have it yet: then the source says that
    both names are of one person. It shows nothing when several people in Wikidata have
    it. Neither that nor the same ID shows anything when another name says that they are
    a father and a son, or a follower."""
    if not told.is_certain:
        return []
    found = {
        one
        for (one,) in connection.execute(
            "SELECT id FROM list_entries WHERE list_name = 'artist'"
            " AND wikidata_id = ?",
            (told.wikidata_id,),
        )
    }
    known = {artist.wikidata_id, told.wikidata_id} - {None}
    by_name: dict[int, str | None] = {}
    for key in _keys_of(told.names.values()) - artist.keys:
        called = _called(connection, key)
        if len(known | set(called.values()) - {None}) <= 1:
            by_name |= called
    if len(known | set(by_name.values()) - {None}) <= 1:
        found |= by_name.keys()
    names = [*names_given(artist.names), *told.names.values()]
    return [
        one
        for one in sorted(found - {artist.id})
        if not tell_apart(names, names_given(_read(connection, one).names))
    ]


def _called(connection: sqlite3.Connection, key: str) -> dict[int, str | None]:
    """Return the artists to whom somebody else than the Curator gave a name, with their
    IDs in Wikidata."""
    return dict(
        connection.execute(
            "SELECT id, wikidata_id FROM entry_texts JOIN list_entries ON id = entry_id"
            " WHERE entry_texts.name_key = ? AND part = 'name'"
            " AND list_name = 'artist'"
            " AND json_extract(origin, '$.type') != 'curator'",
            (key,),
        ).fetchall()
    )


def _learned(
    connection: sqlite3.Connection,
    artist: _Artist,
    told: ToldArtist,
    *,
    gave_the_artist: bool,
) -> _Artist:
    """Give an artist the names and the ID that a source tells, and return them.

    As long as the match is not certain, a name that another artist has is left out:
    once it is, that name shows that the two are one."""
    if not told.is_certain:
        free = {
            language: name
            for language, name in told.names.items()
            if not _called(connection, name_key(name)).keys() - {artist.id}
        }
        told = replace(told, names=free, wikidata_id=None)
    names = with_names_told(
        artist.names,
        told,
        shown_language(connection),
        gave_the_artist=gave_the_artist,
    )
    wikidata_id = artist.wikidata_id or told.wikidata_id
    before = names_given(artist.names)
    if told.is_certain:
        # In a language that has a name already, it leads to the artist all the same,
        # unless it leads to somebody else.
        meant = find_entries(connection, "artist", told.names.values())
        before += [
            name
            for name in told.names.values()
            if name_key(name) not in meant or meant[name_key(name)].id == artist.id
        ]
    return _stored(connection, artist.id, names, wikidata_id, before)


def _made_one(connection: sqlite3.Connection, stays: _Artist, goes: _Artist) -> _Artist:
    """Let an artist go on as another one, for every work, also a missing one, and every
    saved search. Return the one who stays."""
    names = names_of_one(stays.names, goes.names, shown_language(connection))
    go_on_as(connection, goes.id, stays.id)
    wikidata_id = stays.wikidata_id or goes.wikidata_id
    before = [*names_given(stays.names), *names_given(goes.names)]
    return _stored(connection, stays.id, names, wikidata_id, before)


def _stored(
    connection: sqlite3.Connection,
    artist_id: int,
    names: Names,
    wikidata_id: str | None,
    before: Iterable[str],
) -> _Artist:
    """Store what is known about an artist, who goes on to be found by the names from
    before that they have in no language any more."""
    replace_texts(connection, artist_id, EntryTexts(names))
    connection.execute(
        "UPDATE list_entries SET wikidata_id = ? WHERE id = ?", (wikidata_id, artist_id)
    )
    after = (one.text for one in names.values())
    remember_lost(connection, "artist", before, after, artist_id)
    return _read(connection, artist_id)


def _keys_of(names: Iterable[str]) -> set[str]:
    return {name_key(name) for name in names}


def _are_two(one: str | None, other: str | None) -> bool:
    """Tell whether Wikidata knows that two artists are two people."""
    return one is not None and other is not None and one != other


def _has_id(artist: _Artist, wikidata_id: str | None) -> bool:
    return wikidata_id is not None and artist.wikidata_id == wikidata_id


def _each_once(showed: list[str], shows: str) -> tuple[str, ...]:
    """Return the names that showed, each once and the one that shows now first, or none
    when they were all the same."""
    names = {name_key(name): name for name in reversed(showed)}
    first = names.pop(name_key(shows), None)
    others = tuple(reversed(names.values()))
    every = others if first is None else (first, *others)
    return every if len(every) > 1 else ()

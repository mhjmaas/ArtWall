"""The names of the artist, the style, the tags, and the collections of works that are
missing in a language, and keeping what the Curator calls them, in SQL that runs in the
caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace

from artwall.artworks.artists.one_artist import with_name_translated
from artwall.artworks.origins import CURATOR
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.artworks.texts import (
    Text,
    Texts,
    is_missing,
    text_to_show,
    text_to_translate,
    with_language_told,
    with_text,
)
from artwall.catalog.lists.artists.stored import read_artist, store_artist
from artwall.catalog.lists.changes import remember_lost
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.saving.artists import ids_of_known_artists
from artwall.catalog.translating.lacking import lacking_artists
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN


@dataclass(frozen=True)
class LackingName:
    """An entry without a name in a language."""

    entry_id: int
    kind: EntryType
    name: str
    """The one to translate."""
    language: str
    """That of this name, which can be not known."""
    about: str = ""
    """What belongs in it, for one of the lists."""


@dataclass(frozen=True)
class GivenName:
    """What the Curator calls an entry in a language."""

    of: LackingName
    name: str
    language_told: str = NOT_KNOWN
    """The language of the name that it has, when that was not known."""


def entries_of_work(connection: sqlite3.Connection, work: int) -> list[int]:
    """Return the IDs of the entries that a work has, by its number: first its artist,
    then its style, and then the others in their order."""
    row = connection.execute(
        "SELECT artist_id, style_id FROM artworks WHERE number = ?", (work,)
    ).fetchone()
    others = connection.execute(
        "SELECT entry_id FROM artwork_entries JOIN list_entries ON id = entry_id"
        " WHERE work = ? AND NOT taken_off ORDER BY list_name DESC, position",
        (work,),
    )
    return [one for one in (*(row or ()), *(one for (one,) in others)) if one]


def names_lacking(
    connection: sqlite3.Connection, language: str, entry_ids: Collection[int]
) -> list[LackingName]:
    """Return those of the entries that have a name, but none in a language."""
    kinds = {
        entry_id: kind
        for entry_id, kind in connection.execute(
            "SELECT id, list_name FROM list_entries"
            " WHERE id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(entry_ids)),),
        )
    }
    artists = [one for one, kind in kinds.items() if kind == "artist"]
    artists_lacking = lacking_artists(connection, language, artists)
    texts = read_texts(connection, kinds)
    found = []
    for entry_id in dict.fromkeys(entry_ids):
        if entry_id not in texts:
            continue
        original = text_to_translate(texts[entry_id].names, language)
        kind = kinds[entry_id]
        if original is None or (kind == "artist" and entry_id not in artists_lacking):
            continue
        about = text_to_show(texts[entry_id].sentences, language)
        found.append(LackingName(entry_id, kind, original[1].text, original[0], about))
    return found


def entries_known(
    connection: sqlite3.Connection, entry_ids: Collection[int]
) -> set[int]:
    """Return those of the entries that the Curator may hear of: the artists of works
    that it may know, and what a work of art has of the lists or what it may choose from
    them. An entry that is only on AI images and other pictures is none."""
    of_lists = {
        entry_id
        for (entry_id,) in connection.execute(
            "SELECT id FROM list_entries AS entry WHERE list_name != 'artist'"
            " AND id IN (SELECT value FROM json_each(?))"
            " AND (listed AND curator_may_use"
            " OR EXISTS (SELECT 1 FROM artworks WHERE style_id = entry.id"
            " AND kind = 'art') OR EXISTS (SELECT 1 FROM artwork_entries"
            " JOIN artworks ON number = work WHERE entry_id = entry.id"
            " AND NOT taken_off AND kind = 'art'))",
            (json.dumps(list(entry_ids)),),
        )
    }
    return of_lists | (ids_of_known_artists(connection) & set(entry_ids))


def keep_given_names(
    connection: sqlite3.Connection, language: str, given: Sequence[GivenName]
) -> bool:
    """Keep what the Curator calls entries in a language, where they still lack it and
    still have the name that it translated. Nothing becomes one with something else by
    that. Return whether anything changed."""
    changed = False
    for one in given:
        before = read_texts(connection, [one.of.entry_id]).get(one.of.entry_id)
        if before is None or text_to_translate(before.names, language) != (
            one.of.language,
            before.names.get(one.of.language),
        ):
            continue
        if before.names[one.of.language].text != one.of.name:
            continue
        if one.of.kind == "artist":
            _keep_artist(connection, language, one)
        else:
            _keep_entry(connection, language, one, before)
        changed = True
    return changed


def _keep_artist(
    connection: sqlite3.Connection, language: str, given: GivenName
) -> None:
    """Keep the name of an artist. One that somebody else has could say that the two are
    one, so then the name that they have counts in this language too."""
    artist = read_artist(connection, given.of.entry_id)
    name = tidy_name(given.name)
    is_taken = connection.execute(
        "SELECT 1 FROM entry_texts JOIN list_entries ON id = entry_id"
        " WHERE part = 'name' AND list_name = 'artist' AND entry_texts.name_key = ?"
        " AND id != ?",
        (name_key(name), artist.id),
    ).fetchone()
    names = with_name_translated(
        artist.names, language, given.of.name if is_taken else name
    )
    store_artist(connection, artist.id, names, artist.wikidata_id, [])


def _keep_entry(
    connection: sqlite3.Connection, language: str, given: GivenName, before: EntryTexts
) -> None:
    """Keep the name of an entry of the lists. Another one can have the same name, as
    two entries can be called the same in one language."""
    names: Texts = before.names
    made_from = given.of.language
    if made_from == NOT_KNOWN != given.language_told:
        names = with_language_told(names, given.language_told)
        if NOT_KNOWN not in names:
            made_from = given.language_told
    if is_missing(names, language):
        name = tidy_name(given.name)
        kept = name_key(name) == name_key(given.of.name)
        text = Text(name, CURATOR, made_from=made_from, kept=kept)
        names = with_text(names, language, text)
    replace_texts(connection, given.of.entry_id, replace(before, names=dict(names)))
    remember_lost(
        connection,
        given.of.kind,
        [one.text for one in before.names.values()],
        [one.text for one in names.values()],
        given.of.entry_id,
    )

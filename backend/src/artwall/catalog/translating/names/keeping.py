"""Keeping what the Curator made of the names of artists, styles, tags, and collections,
in SQL that runs in the caller's transaction."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from dataclasses import replace
from typing import NamedTuple

from artwall.artworks.artists.one_artist import with_name_translated
from artwall.artworks.origins import CURATOR
from artwall.artworks.search_text import name_key
from artwall.artworks.texts import (
    Text,
    Texts,
    is_missing,
    text_to_translate,
    with_language_told,
    with_text,
)
from artwall.catalog.lists.artists.stored import read_artist, store_artist
from artwall.catalog.lists.changes import remember_lost
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.translating.again import entry_as_lacking, note_entries_made
from artwall.catalog.translating.gained import entries_gained
from artwall.catalog.translating.names.named import GivenName
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN


class KeptNames(NamedTuple):
    """What came of keeping names."""

    any_kept: bool
    """Something was still wanted, and is kept."""
    changed: bool
    """Any of it is something new, and not what they had already."""


def keep_given_names(
    connection: sqlite3.Connection, language: str, given: Mapping[int, GivenName]
) -> KeptNames:
    """Keep what the Curator made of entries in a language, by their IDs, where they
    still lack it, or have only its own translation that is to be made again, and still
    have the text that it translated. Nothing becomes one with something else by that.
    The orders that wait for it know then that it is there."""
    made: dict[int, frozenset[str]] = {}
    changed = False
    for entry_id, one in given.items():
        there = read_texts(connection, [entry_id]).get(entry_id)
        if there is None:
            continue
        parts = set()
        before = entry_as_lacking(there, language, one.of.again)
        original = text_to_translate(before.names, language)
        is_same = original is not None and (original[0], original[1].text) == (
            one.of.language,
            one.of.name,
        )
        if one.name is not None and is_same:
            if one.of.kind == "artist":
                _keep_artist(connection, entry_id, language, one, one.name)
            else:
                _keep_name(connection, entry_id, language, one, one.name, there)
            parts.add("name")
        if (
            one.sentence is not None
            and one.of.sentence is not None
            and _keep_sentence(connection, entry_id, language, one, one.sentence)
        ):
            parts.add("sentence")
        if parts:
            made[entry_id] = frozenset(parts)
            changed |= read_texts(connection, [entry_id]).get(entry_id) != there
    note_entries_made(connection, language, made)
    named = [one for one, parts in made.items() if "name" in parts]
    entries_gained(connection, named, language)
    return KeptNames(bool(made), changed)


def _keep_artist(
    connection: sqlite3.Connection,
    entry_id: int,
    language: str,
    given: GivenName,
    called: str,
) -> None:
    """Keep the name of an artist. One that somebody else has could say that the two are
    one, so then the name that they have counts in this language too."""
    artist = read_artist(connection, entry_id)
    name = tidy_name(called)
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


def _keep_name(
    connection: sqlite3.Connection,
    entry_id: int,
    language: str,
    given: GivenName,
    called: str,
    before: EntryTexts,
) -> None:
    """Keep the name of an entry of the lists. Another one can have the same name, as
    two entries can be called the same in one language."""
    names: Texts = entry_as_lacking(before, language, given.of.again).names
    made_from = given.of.language
    if made_from == NOT_KNOWN != given.language_told:
        names = with_language_told(names, given.language_told)
        if NOT_KNOWN not in names:
            made_from = given.language_told
    if is_missing(names, language):
        name = tidy_name(called)
        kept = name_key(name) == name_key(given.of.name)
        text = Text(name, CURATOR, made_from=made_from, kept=kept)
        names = with_text(names, language, text)
    replace_texts(connection, entry_id, replace(before, names=dict(names)))
    remember_lost(
        connection,
        given.of.kind,
        [one.text for one in before.names.values()],
        [one.text for one in names.values()],
        entry_id,
    )


def _keep_sentence(
    connection: sqlite3.Connection,
    entry_id: int,
    language: str,
    given: GivenName,
    sentence: str,
) -> bool:
    """Keep what belongs in an entry, and return whether it was still wanted."""
    there = read_texts(connection, [entry_id])[entry_id]
    texts = entry_as_lacking(there, language, given.of.again & {"sentence"})
    found = text_to_translate(texts.sentences, language)
    if found is None or given.of.sentence is None:
        return False
    if found[1].text != given.of.sentence.text:
        return False
    text = Text(sentence, CURATOR, made_from=found[0])
    sentences = with_text(texts.sentences, language, text)
    replace_texts(connection, entry_id, replace(texts, sentences=sentences))
    return True

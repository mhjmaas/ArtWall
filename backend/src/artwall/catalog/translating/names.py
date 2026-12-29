"""The names of artists, styles, tags, and collections that are missing in a language,
with the sentences about what belongs there, and keeping what the Curator made of them,
in SQL that runs in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Literal, NamedTuple

from artwall.artworks.artists.one_artist import with_name_translated
from artwall.artworks.origins import CURATOR
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType, ListName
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
from artwall.catalog.translating.lacking_artists import lacking_artists
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.telling import language_of


class ListedKey(NamedTuple):
    """An artist, or an entry of the lists."""

    list_name: EntryType
    entry_id: int


Source = Literal["suggestion", "proposal"]


class ProposedKey(NamedTuple):
    """An entry that the Curator proposes and nobody added yet, by its first name."""

    source: Source
    list_name: ListName
    name_key: str


EntryKey = ListedKey | ProposedKey


class Original(NamedTuple):
    """A text to translate."""

    text: str
    language: str
    """That of the text, which can be not known."""


@dataclass(frozen=True)
class LackingName:
    """An entry without a name in a language, or without the sentence about it."""

    key: EntryKey
    kind: EntryType
    name: str
    """The one to translate, or when only something else is missing, the one that it has
    in the language."""
    language: str
    """That of this name, which can be not known."""
    about: str = ""
    """What belongs in it, for one of the lists."""
    lacks_name: bool = True
    sentence: Original | None = None
    """What belongs in it, when that is missing too and asked for."""
    reason: Original | None = None
    """Why the Curator proposes it, likewise."""

    @property
    def is_done(self) -> bool:
        """Whether nothing of it is missing."""
        return not (self.lacks_name or self.sentence or self.reason)


@dataclass(frozen=True)
class GivenName:
    """What the Curator made of an entry in a language. None is what it did not give, or
    was not asked for."""

    of: LackingName
    name: str | None = None
    language_told: str = NOT_KNOWN
    """The language of the name that it has, when that was not known."""
    sentence: str | None = None
    reason: str | None = None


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
    """Return those of the entries that have a name, but none in a language, as far as
    the Curator may hear of them."""
    known = entries_known(connection, entry_ids)
    return _names_lacking(
        connection, language, [one for one in entry_ids if one in known]
    )


def _names_lacking(
    connection: sqlite3.Connection, language: str, entry_ids: Collection[int]
) -> list[LackingName]:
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
        key = ListedKey(kind, entry_id)
        found.append(LackingName(key, kind, original[1].text, original[0], about))
    return found


def texts_lacking(
    connection: sqlite3.Connection, language: str, entry_ids: Collection[int]
) -> list[LackingName]:
    """Return the same with the sentences of styles, tags, and collections, also of
    those that only lack that."""
    known = entries_known(connection, entry_ids)
    entry_ids = [one for one in entry_ids if one in known]
    by_id = {one.key: one for one in _names_lacking(connection, language, entry_ids)}
    kinds: dict[int, EntryType] = dict(
        connection.execute(
            "SELECT id, list_name FROM list_entries WHERE list_name != 'artist'"
            " AND id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(entry_ids)),),
        ).fetchall()
    )
    texts = read_texts(connection, kinds)
    for entry_id, kind in kinds.items():
        if entry_id not in texts:
            continue
        sentence = _sentence_to_translate(texts[entry_id].sentences, language)
        if sentence is None:
            continue
        key = ListedKey(kind, entry_id)
        named = by_id.get(key) or LackingName(
            key,
            kind,
            text_to_show(texts[entry_id].names, language),
            language,
            lacks_name=False,
        )
        by_id[key] = replace(named, about="", sentence=sentence)
    return list(by_id.values())


def _sentence_to_translate(sentences: Texts, language: str) -> Original | None:
    """Return the sentence that is missing in a language, unless its words tell that it
    is in that already."""
    found = text_to_translate(sentences, language)
    if found is None:
        return None
    place, original = found
    told = language_of(original.text) if place == NOT_KNOWN else place
    return None if told == language else Original(original.text, told)


def entries_known(
    connection: sqlite3.Connection, entry_ids: Collection[int]
) -> set[int]:
    """Return those of the entries that the Curator may hear of: the artists of works
    that it may know, and what a work of art has of the lists or what it may choose from
    them. An entry that is only on AI images and other pictures is none."""
    of_lists = {
        entry_id
        for (entry_id,) in connection.execute(
            # Each of the inner ones is worked out once, however many entries there are.
            "SELECT id FROM list_entries WHERE list_name != 'artist'"
            " AND id IN (SELECT value FROM json_each(:entries))"
            " AND (listed AND curator_may_use"
            " OR id IN (SELECT style_id FROM artworks WHERE kind = 'art')"
            " OR id IN (SELECT entry_id FROM artwork_entries"
            " JOIN artworks ON number = work"
            " WHERE entry_id IN (SELECT value FROM json_each(:entries))"
            " AND NOT taken_off AND kind = 'art'))",
            {"entries": json.dumps(list(entry_ids))},
        )
    }
    return of_lists | (ids_of_known_artists(connection) & set(entry_ids))


def of_entries(given: Iterable[GivenName]) -> dict[int, GivenName]:
    """Return what was made of artists and entries of the lists, by their IDs."""
    return {
        one.of.key.entry_id: one for one in given if isinstance(one.of.key, ListedKey)
    }


def of_proposed(given: Iterable[GivenName]) -> dict[ProposedKey, GivenName]:
    """Return what was made of what is only proposed."""
    return {one.of.key: one for one in given if isinstance(one.of.key, ProposedKey)}


def keep_given_names(
    connection: sqlite3.Connection, language: str, given: Mapping[int, GivenName]
) -> bool:
    """Keep what the Curator made of entries in a language, by their IDs, where they
    still lack it and still have the text that it translated. Nothing becomes one with
    something else by that. Return whether anything changed."""
    changed = False
    for entry_id, one in given.items():
        before = read_texts(connection, [entry_id]).get(entry_id)
        if before is None:
            continue
        original = text_to_translate(before.names, language)
        is_same = original is not None and (original[0], original[1].text) == (
            one.of.language,
            one.of.name,
        )
        if one.name is not None and is_same:
            if one.of.kind == "artist":
                _keep_artist(connection, entry_id, language, one, one.name)
            else:
                _keep_name(connection, entry_id, language, one, one.name, before)
            changed = True
        if one.sentence is not None and one.of.sentence is not None:
            sentence = one.of.sentence.text, one.sentence
            changed |= _keep_sentence(connection, entry_id, language, *sentence)
    return changed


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
    names: Texts = before.names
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
    original: str,
    sentence: str,
) -> bool:
    texts = read_texts(connection, [entry_id])[entry_id]
    found = text_to_translate(texts.sentences, language)
    if found is None or found[1].text != original:
        return False
    text = Text(sentence, CURATOR, made_from=found[0])
    sentences = with_text(texts.sentences, language, text)
    replace_texts(connection, entry_id, replace(texts, sentences=sentences))
    return True

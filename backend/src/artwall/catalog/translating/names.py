"""The names of artists, styles, tags, and collections that are missing in a language,
with the sentences about what belongs there, and keeping what the Curator made of them,
in SQL that runs in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable, Mapping
from dataclasses import replace
from typing import NamedTuple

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
from artwall.catalog.translating.again import (
    NOTHING,
    PartsOfEntries,
    entry_as_lacking,
)
from artwall.catalog.translating.lacking_artists import lacking_artists
from artwall.catalog.translating.named import (
    GivenName,
    LackingName,
    ListedKey,
    Original,
    ProposedKey,
)
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.telling import language_of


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
    connection: sqlite3.Connection,
    language: str,
    entry_ids: Collection[int],
    *,
    again: PartsOfEntries = NOTHING,
) -> list[LackingName]:
    """Return those of the entries that have a name, but none in a language, or one that
    is to be made again, as far as the Curator may hear of them."""
    known = entries_known(connection, entry_ids)
    entry_ids = [one for one in entry_ids if one in known]
    return all_names_lacking(connection, language, entry_ids, again=again)


def all_names_lacking(
    connection: sqlite3.Connection,
    language: str,
    entry_ids: Collection[int],
    *,
    again: PartsOfEntries = NOTHING,
) -> list[LackingName]:
    """Return the same, whether the Curator may hear of them or not. To find that out
    goes through all works, and is not needed for the entries of works of art."""
    kinds = {
        entry_id: kind
        for entry_id, kind in connection.execute(
            "SELECT id, list_name FROM list_entries"
            " WHERE id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(entry_ids)),),
        )
    }
    artists = [one for one, kind in kinds.items() if kind == "artist"]
    artists_lacking = lacking_artists(connection, language, artists, again=again)
    texts = _texts_to_translate(connection, language, kinds, again)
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
        made = again.get(entry_id, frozenset())
        found.append(
            LackingName(key, kind, original[1].text, original[0], about, again=made)
        )
    return found


def _texts_to_translate(
    connection: sqlite3.Connection,
    language: str,
    entry_ids: Iterable[int],
    again: PartsOfEntries,
) -> dict[int, EntryTexts]:
    """Return the texts of entries without what is to be made again."""
    return {
        entry_id: entry_as_lacking(texts, language, again.get(entry_id, ()))
        for entry_id, texts in read_texts(connection, entry_ids).items()
    }


def texts_lacking(
    connection: sqlite3.Connection,
    language: str,
    entry_ids: Collection[int],
    *,
    again: PartsOfEntries = NOTHING,
) -> list[LackingName]:
    """Return the same with the sentences of styles, tags, and collections, also of
    those that only lack that."""
    known = entries_known(connection, entry_ids)
    entry_ids = [one for one in entry_ids if one in known]
    lacking = all_names_lacking(connection, language, entry_ids, again=again)
    by_id = {one.key: one for one in lacking}
    kinds: dict[int, EntryType] = dict(
        connection.execute(
            "SELECT id, list_name FROM list_entries WHERE list_name != 'artist'"
            " AND id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(entry_ids)),),
        ).fetchall()
    )
    texts = _texts_to_translate(connection, language, kinds, again)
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
            again=again.get(entry_id, frozenset()),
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


class KeptNames(NamedTuple):
    """What came of keeping names."""

    made: PartsOfEntries
    """What was kept of which entries."""
    changed: bool
    """Any of it is something new, and not what they had already."""


def keep_given_names(
    connection: sqlite3.Connection, language: str, given: Mapping[int, GivenName]
) -> KeptNames:
    """Keep what the Curator made of entries in a language, by their IDs, where they
    still lack it, or have only its own translation that is to be made again, and still
    have the text that it translated. Nothing becomes one with something else by
    that."""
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
    return KeptNames(made, changed)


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

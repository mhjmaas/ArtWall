"""The names of artists, styles, tags, and collections that are missing in a language,
with the sentences about what belongs there, in SQL that runs in the caller's
transaction. Keeping what the Curator makes of them is in keeping.py."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable
from dataclasses import replace

from artwall.artworks.starter_lists import EntryType
from artwall.artworks.texts import Texts, text_to_show, text_to_translate
from artwall.catalog.lists.texts import EntryTexts, read_texts
from artwall.catalog.saving.artists import known_among
from artwall.catalog.translating.again import NOTHING, PartsOfEntries, entry_as_lacking
from artwall.catalog.translating.names.artists import lacking_artists
from artwall.catalog.translating.names.named import (
    GivenName,
    LackingName,
    ListedKey,
    Original,
    ProposedKey,
)
from artwall.languages.telling import known_language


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
    lacking = all_names_lacking(connection, language, entry_ids, again=again)
    by_id = {one.key.entry_id: one for one in lacking if isinstance(one.key, ListedKey)}
    if not by_id:
        return []
    # Only now, because this looks at other works too, and most works lack no name.
    known = entries_known(connection, by_id)
    return [one for entry_id, one in by_id.items() if entry_id in known]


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
    told = known_language(original.text, place)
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
    return of_lists | known_among(connection, entry_ids)


def of_entries(given: Iterable[GivenName]) -> dict[int, GivenName]:
    """Return what was made of artists and entries of the lists, by their IDs."""
    return {
        one.of.key.entry_id: one for one in given if isinstance(one.of.key, ListedKey)
    }


def of_proposed(given: Iterable[GivenName]) -> dict[ProposedKey, GivenName]:
    """Return what was made of what is only proposed."""
    return {one.of.key: one for one in given if isinstance(one.of.key, ProposedKey)}

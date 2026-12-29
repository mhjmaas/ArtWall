"""Which entries show a name in another language than Artwall's, because they have none in
that one, and what entries are called beside the name that shows."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.ids import find_entries
from artwall.catalog.lists.texts import Part
from artwall.catalog.texts.language import shown_language
from artwall.languages.offered import ENGLISH, NOT_KNOWN
from artwall.languages.showing import language_to_show


def other_languages(
    connection: sqlite3.Connection,
    entry_ids: Iterable[int] | None = None,
    part: Part = "name",
) -> dict[int, str]:
    """Return the language of the name that shows, or of the sentence about what belongs
    there, for those of some entries, or of all, that have none in the language of the catalog. One that nobody told is left out, and
    so are the artists: people are called the same in most languages."""
    chosen = shown_language(connection)
    which, values = "", {"chosen": chosen, "part": part}
    if entry_ids is not None:
        which = " AND id IN (SELECT value FROM json_each(:ids))"
        values["ids"] = json.dumps(list(entry_ids))
    names: defaultdict[int, dict[str, str]] = defaultdict(dict)
    for entry_id, language, text in connection.execute(
        "SELECT entry_id, language, text FROM entry_texts"
        " JOIN list_entries ON id = entry_id"
        f" WHERE part = :part AND list_name != 'artist'{which}"
        " AND NOT EXISTS (SELECT 1 FROM entry_texts AS own"
        " WHERE own.entry_id = id AND own.part = :part AND own.language = :chosen)",
        values,
    ):
        names[entry_id][language] = text
    found = {}
    for entry_id, texts in names.items():
        language = language_to_show(texts, chosen)
        if language is not None and language != NOT_KNOWN:
            found[entry_id] = language
    return found


def names_beside(
    connection: sqlite3.Connection, entry_ids: Iterable[int] | None = None
) -> dict[int, dict[str, str]]:
    """Return the names of some entries, or of all, artists included, that differ from the
    one that shows, by their languages: first English, and last one whose language nobody
    told. Entries without any are left out."""
    which, values = "", {"english": ENGLISH, "not_known": NOT_KNOWN}
    if entry_ids is not None:
        which = " AND id IN (SELECT value FROM json_each(:ids))"
        values["ids"] = json.dumps(list(entry_ids))
    names: defaultdict[int, dict[str, str]] = defaultdict(dict)
    for entry_id, language, text in connection.execute(
        "SELECT entry_id, language, text FROM entry_texts AS one"
        " JOIN list_entries AS entry ON id = entry_id"
        f" WHERE part = 'name' AND one.name_key != entry.name_key{which}"
        " ORDER BY language != :english, language = :not_known, language",
        values,
    ):
        names[entry_id][language] = text
    return dict(names)


def by_name(languages: Mapping[int, str], names: Mapping[int, str]) -> dict[str, str]:
    """Return the languages of some entries by the names that they show. A name that
    another one of them shows in the language of the catalog is left out."""
    own = {name for entry_id, name in names.items() if entry_id not in languages}
    return {
        name: languages[entry_id]
        for entry_id, name in names.items()
        if entry_id in languages and name not in own
    }


def names_that_show_otherwise(
    connection: sqlite3.Connection, list_name: ListName
) -> dict[str, str]:
    """Return the names that mean an entry of a list without showing, such as those in
    other languages, each with the one that shows."""
    names = [
        name
        for (name,) in connection.execute(
            "SELECT DISTINCT text FROM entry_texts JOIN list_entries ON id = entry_id"
            " WHERE part = 'name' AND listed AND list_name = ?",
            (list_name,),
        )
    ]
    meant = find_entries(connection, list_name, names)
    shown = {name: meant.get(name_key(name)) for name in names}
    return {
        name: entry.name
        for name, entry in shown.items()
        if entry and entry.listed and name_key(entry.name) != name_key(name)
    }

"""The entries of the lists as Settings shows them, with how many artworks and saved
searches use each."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace

from artwall.artworks.name_order import name_order
from artwall.artworks.origins import ARTWALL
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.artworks.texts import Texts, text_to_go_by, text_to_show
from artwall.catalog.lists.entries import LIST_NAMES
from artwall.catalog.lists.ids import find_entries, names_of_entries
from artwall.catalog.lists.other_languages import other_languages
from artwall.catalog.lists.same_names import OtherName, to_combine, told_apart
from artwall.catalog.lists.texts import read_texts
from artwall.catalog.texts.language import shown_language
from artwall.languages.offered import NOT_KNOWN


@dataclass(frozen=True)
class ListEntry:
    """A style, tag, or collection to choose from, with how much uses it."""

    id: int
    name: str
    # That of the name, when it has none in the language of the catalog.
    language: str | None
    # What tells it apart from another entry that shows the same name.
    other_name: OtherName | None
    # The older entry of the same name that a user could combine it with, unless the user
    # keeps both.
    combine_into: int | None
    # The name that it shows came with Artwall.
    from_starter_list: bool
    # The keys of the names that mean it, in any language. None when the name that it
    # shows means another entry, because then nobody can tell the two apart by name.
    meant_by: tuple[str, ...]
    # What belongs here, in a sentence; empty when the user has not said.
    description: str
    # That of the sentence, when it has none in the language of the catalog.
    description_language: str | None
    # The languages in which it still says something once that is emptied. The
    # translation that Artwall brings of the emptied one is no news to anybody.
    other_descriptions: tuple[str, ...]
    curator_may_use: bool
    # It came from sidecars or keywords in the pictures.
    from_files: bool
    count: int
    searches: int


def by_any_name(entries: Iterable[ListEntry]) -> dict[str, ListEntry]:
    """Return entries of one list by the keys of the names that mean them."""
    return {key: entry for entry in entries for key in entry.meant_by}


def read_entries(
    connection: sqlite3.Connection, works: Counter[int], searches: Counter[int]
) -> dict[ListName, list[ListEntry]]:
    """Return the entries of every list in the order of their names, with how many
    artworks and saved searches have each, by its ID."""
    lists: dict[ListName, list[ListEntry]] = {name: [] for name in LIST_NAMES}
    meant_by = _names_that_mean(connection)
    languages = other_languages(connection)
    of_sentences = other_languages(connection, part="sentence")
    rows = connection.execute(
        "SELECT * FROM list_entries WHERE listed ORDER BY id"
    ).fetchall()
    texts = read_texts(connection, [row["id"] for row in rows])
    chosen = shown_language(connection)
    apart = {
        entry_id: other
        for name in LIST_NAMES
        for entry_id, other in told_apart(connection, name).items()
    }
    combine_into = to_combine(connection)
    for row in sorted(rows, key=lambda one: name_order(one["name"])):
        own = texts[row["id"]]
        lists[row["list_name"]].append(
            ListEntry(
                id=row["id"],
                name=row["name"],
                language=languages.get(row["id"]),
                other_name=apart.get(row["id"]),
                combine_into=combine_into.get(row["id"]),
                from_starter_list=any(
                    one.text == row["name"] and one.origin == ARTWALL
                    for one in own.names.values()
                ),
                meant_by=meant_by.get(row["id"], ()),
                description=row["description"],
                description_language=of_sentences.get(row["id"]),
                other_descriptions=_that_stay(own.sentences, chosen),
                curator_may_use=bool(row["curator_may_use"]),
                from_files=bool(row["from_files"]),
                count=works[row["id"]],
                searches=searches[row["id"]],
            )
        )
    return lists


def read_in(
    connection: sqlite3.Connection,
    lists: dict[ListName, list[ListEntry]],
    language: str,
) -> dict[ListName, list[ListEntry]]:
    """Return the lists with their names in a language, and with what belongs in each
    entry now: in another one where the sentence in this one is outdated."""
    texts = read_texts(connection)
    return {
        list_name: [
            replace(
                entry,
                name=text_to_show(texts[entry.id].names, language),
                description=text_to_go_by(texts[entry.id].sentences, language),
            )
            for entry in entries
        ]
        for list_name, entries in lists.items()
    }


def _that_stay(sentences: Texts, chosen: str) -> tuple[str, ...]:
    """Return the languages that have a sentence beside the chosen one."""
    return tuple(
        sorted(
            language
            for language, one in sentences.items()
            if one.text
            and language not in (chosen, NOT_KNOWN)
            and (one.origin, one.made_from) != (ARTWALL, chosen)
        )
    )


def _names_that_mean(connection: sqlite3.Connection) -> dict[int, tuple[str, ...]]:
    """Return the keys of the names that mean each entry, by its ID."""
    found: defaultdict[int, list[str]] = defaultdict(list)
    for list_name in LIST_NAMES:
        names = [
            name
            for (name,) in connection.execute(
                "SELECT DISTINCT text FROM entry_texts JOIN list_entries"
                " ON id = entry_id WHERE part = 'name' AND listed AND list_name = ?",
                (list_name,),
            )
        ]
        for key, entry in find_entries(connection, list_name, names).items():
            found[entry.id].append(key)
    shown = names_of_entries(connection, found)
    return {
        entry_id: tuple(keys)
        for entry_id, keys in found.items()
        if name_key(shown[entry_id]) in keys
    }

"""The entries of the lists, and how many artworks and saved searches use each."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import get_args

from artwall.artworks.name_order import in_name_order, name_order
from artwall.artworks.origins import USER, Origin
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.artworks.texts import Text, combined, text_to_show, with_text
from artwall.catalog.lists.ids import (
    Entry,
    find_entries,
    find_one,
    find_shown,
    find_unlisted,
    go_on_as,
    insert_entry,
    names_of_entries,
)
from artwall.catalog.lists.other_languages import other_languages
from artwall.catalog.lists.texts import (
    EntryTexts,
    read_texts,
    replace_texts,
)
from artwall.catalog.texts.language import shown_language
from artwall.core.text import tidy_name

LIST_NAMES: tuple[ListName, ...] = get_args(ListName)


@dataclass(frozen=True)
class ListEntry:
    """A style, tag, or collection to choose from, with how much uses it."""

    id: int
    name: str
    # That of the name, when it has none in the language of the catalog.
    language: str | None
    # The keys of the names that mean it, in any language. None when the name that it
    # shows means another entry, because then nobody can tell the two apart by name.
    meant_by: tuple[str, ...]
    # What belongs here, in a sentence; empty when the user has not said.
    description: str
    # That of the sentence, when it has none in the language of the catalog.
    description_language: str | None
    curator_may_use: bool
    # It came from sidecars or keywords in the pictures.
    from_files: bool
    count: int
    searches: int


def by_any_name(entries: Iterable[ListEntry]) -> dict[str, ListEntry]:
    """Return entries of one list by the keys of the names that mean them."""
    return {key: entry for entry in entries for key in entry.meant_by}


def forget_earlier_name(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> None:
    """Forget what became of a name, because a user has it in the list again."""
    connection.execute(
        "DELETE FROM earlier_names WHERE list_name = ? AND name_key = ?",
        (list_name, name_key(name)),
    )


def add_entry(
    connection: sqlite3.Connection,
    list_name: ListName,
    name: str,
    *,
    language: str,
    origin: Origin,
    description: str = "",
    from_files: bool = False,
    by_user: bool = False,
    beside_hidden: bool = False,
) -> bool:
    """Add a name to a list unless one of its entries has it in any language, and tell
    whether it did. Whoever sees the list can add a name beside_hidden ones: then only
    one that an entry shows is there already.

    A name from the files starts switched off, so that only the user adds works to
    it. One that a user made is theirs, which a proposal of the Curator never undoes.
    One that a user adds again is back, also for newly scanned files. It is a new entry
    with another ID, but what was taken off a work under its name stays off.
    """
    if not name_key(name):
        return False
    find = find_shown if beside_hidden else find_entry
    if find(connection, list_name, name) is not None:
        return False
    known = find_unlisted(connection, list_name, name)
    texts = EntryTexts({language: Text(tidy_name(name), origin)})
    if description:
        texts.sentences[language] = Text(description, origin)
    add_texts_to_list(
        connection, list_name, texts, known, from_files=from_files, by_user=by_user
    )
    return True


def list_again(
    connection: sqlite3.Connection, list_name: ListName, known: Entry
) -> None:
    """List an entry that no list shows, because a work has it, with all its names."""
    add_texts_to_list(
        connection, list_name, EntryTexts(), known, from_files=list_name != "style"
    )


def add_texts_to_list(
    connection: sqlite3.Connection,
    list_name: ListName,
    texts: EntryTexts,
    known: Entry | None,
    *,
    from_files: bool = False,
    by_user: bool = False,
) -> None:
    """Add an entry to a list. One that was known without being in it goes on as the new
    one, which takes over the names in the languages that it lacks."""
    if known is not None:
        names = read_texts(connection, [known.id])[known.id].names
        chosen = shown_language(connection)
        texts = EntryTexts(combined(texts.names, names, chosen), texts.sentences)
    added = insert_entry(
        connection,
        list_name,
        texts,
        listed=True,
        curator_may_use=not from_files,
        from_files=from_files,
        by_user=by_user,
    )
    if known is not None:
        go_on_as(connection, known.id, added)
    if not from_files:
        for one in texts.names.values():
            forget_earlier_name(connection, list_name, one.text)


def read_entries(
    connection: sqlite3.Connection, works: Counter[int], searches: Counter[int]
) -> dict[ListName, list[ListEntry]]:
    """Return the entries of every list in the order of their names, with how many
    artworks and saved searches have each, by its ID."""
    lists: dict[ListName, list[ListEntry]] = {name: [] for name in LIST_NAMES}
    meant_by = _names_that_mean(connection)
    languages = other_languages(connection)
    of_sentences = other_languages(connection, part="sentence")
    rows = connection.execute("SELECT * FROM list_entries WHERE listed ORDER BY id")
    for row in sorted(rows, key=lambda one: name_order(one["name"])):
        lists[row["list_name"]].append(
            ListEntry(
                id=row["id"],
                name=row["name"],
                language=languages.get(row["id"]),
                meant_by=meant_by.get(row["id"], ()),
                description=row["description"],
                description_language=of_sentences.get(row["id"]),
                curator_may_use=bool(row["curator_may_use"]),
                from_files=bool(row["from_files"]),
                count=works[row["id"]],
                searches=searches[row["id"]],
            )
        )
    return lists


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


def switched_off(connection: sqlite3.Connection) -> dict[ListName, set[str]]:
    """Return the keys of the names that the Curator may not use, by list."""
    found: dict[ListName, set[str]] = {name: set() for name in LIST_NAMES}
    for row in connection.execute(
        "SELECT list_name, name_key FROM list_entries"
        " WHERE listed AND NOT curator_may_use"
    ):
        found[row["list_name"]].add(row["name_key"])
    return found


def find_entry(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> Entry | None:
    """Return the entry that a list shows for a name, or None if it is not there."""
    found = find_one(connection, list_name, name)
    return found if found is not None and found.listed else None


def entry_with_id(
    connection: sqlite3.Connection, list_name: ListName, entry_id: int
) -> Entry | None:
    """Return the entry that a list shows by its ID, or None if it is not there."""
    row = connection.execute(
        "SELECT id, name FROM list_entries WHERE id = ? AND list_name = ? AND listed",
        (entry_id, list_name),
    ).fetchone()
    return None if row is None else Entry(row["id"], row["name"], True)


def entry_names(connection: sqlite3.Connection, list_name: ListName) -> dict[int, str]:
    """Return the names of a list in their order, by the IDs of the entries."""
    return in_name_order(
        dict(
            connection.execute(
                "SELECT id, name FROM list_entries WHERE list_name = ? AND listed"
                " ORDER BY id",
                (list_name,),
            ).fetchall()
        )
    )


def describe_entry(
    connection: sqlite3.Connection,
    entry: Entry,
    description: str | None,
    curator_may_use: bool | None,
    language: str | None = None,
) -> None:
    """Change what an entry says in a language, or else in that of the catalog, and
    whether the Curator may use it. None leaves it as it is. The entry is the user's
    now."""
    if description is not None:
        say(connection, entry.id, description, USER, language)
    connection.execute(
        "UPDATE list_entries SET curator_may_use = coalesce(?, curator_may_use),"
        " by_user = 1 WHERE id = ?",
        (curator_may_use, entry.id),
    )


def say(
    connection: sqlite3.Connection,
    entry_id: int,
    description: str,
    origin: Origin,
    language: str | None = None,
) -> None:
    """Change what belongs in an entry, in a language or else in that of the catalog. A
    sentence that shows there already is left alone, also one in another language."""
    language = language or shown_language(connection)
    texts = read_texts(connection, [entry_id])[entry_id]
    if description == text_to_show(texts.sentences, language):
        return
    sentences = with_text(texts.sentences, language, Text(description, origin))
    replace_texts(connection, entry_id, EntryTexts(texts.names, sentences))

"""The entries of the lists, and how many artworks and saved searches use each."""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import get_args

from artwall.artworks.origins import CURATOR, USER, Origin
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, StarterEntry, starter_entries
from artwall.catalog.language import shown_language
from artwall.catalog.lists.ids import Entry, find_entries, go_on_as, insert_entry
from artwall.catalog.lists.texts import (
    EntryTexts,
    Text,
    change_text,
    read_texts,
    starter_texts,
    take_over,
)
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN

LIST_NAMES: tuple[ListName, ...] = get_args(ListName)


@dataclass(frozen=True)
class ListEntry:
    """A style, tag, or collection to choose from, with how much uses it."""

    name: str
    # Every other name that means it, such as those in other languages.
    also_called: tuple[str, ...]
    # What belongs here, in a sentence; empty when the user has not said.
    description: str
    curator_may_use: bool
    # It came from sidecars or keywords in the pictures.
    from_files: bool
    count: int
    searches: int


def by_any_name(entries: Iterable[ListEntry]) -> dict[str, ListEntry]:
    """Return entries of one list by the keys of all their names. The name that an entry
    shows goes before one that another has in a language that does not show."""
    entries = list(entries)
    found: dict[str, ListEntry] = {}
    for entry in entries:
        found.setdefault(name_key(entry.name), entry)
    for entry in entries:
        for name in entry.also_called:
            found.setdefault(name_key(name), entry)
    return found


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
) -> bool:
    """Add a name to a list unless one of its entries has it in any language, and tell
    whether it did.

    A name from the files starts switched off, so that only the user adds works to
    it. One that a user made is theirs, which a proposal of the Curator never undoes.
    One that a user adds again is back, also for newly scanned files. It is a new entry
    with another ID, but what was taken off a work under its name stays off.
    """
    if not name_key(name):
        return False
    known = find_entries(connection, list_name, [name]).get(name_key(name))
    if known is not None and known.listed:
        return False
    texts = EntryTexts({language: Text(tidy_name(name), origin)})
    if description:
        texts.sentences[language] = Text(description, origin)
    _list(connection, list_name, texts, known, from_files=from_files, by_user=by_user)
    return True


def list_again(
    connection: sqlite3.Connection, list_name: ListName, known: Entry
) -> None:
    """List an entry that no list shows, because a work has it, with all its names."""
    _list(connection, list_name, EntryTexts(), known, from_files=list_name != "style")


def _list(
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
        texts.names.update(take_over(texts.names, names))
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


def add_starter_entries(connection: sqlite3.Connection) -> int:
    """Add the starter entries of which a list has none of the names, and return how many
    there were."""
    return sum(
        add_starter_entry(connection, list_name, starter)
        for list_name, entries in starter_entries().items()
        for starter in entries
    )


def add_starter_entry(
    connection: sqlite3.Connection,
    list_name: ListName,
    starter: StarterEntry,
    description: str | None = None,
) -> bool:
    """Add a starter entry with its names in every language, unless the list has one of
    them, and tell whether it did. With another description than its own, it says that in
    the language of the catalog alone."""
    found = find_entries(connection, list_name, starter.names.values())
    if any(one.listed for one in found.values()):
        return False
    is_own = description is None or description in starter.sentences.values()
    texts = starter_texts(starter, with_sentences=is_own)
    if description and not is_own:
        texts.sentences[shown_language(connection)] = Text(description, CURATOR)
    _list(connection, list_name, texts, next(iter(found.values()), None))
    return True


def read_entries(
    connection: sqlite3.Connection, works: Counter[int], searches: Counter[int]
) -> dict[ListName, list[ListEntry]]:
    """Return the entries of every list in the order of their names, with how many
    artworks and saved searches have each, by its ID."""
    lists: dict[ListName, list[ListEntry]] = {name: [] for name in LIST_NAMES}
    texts = read_texts(connection)
    for row in connection.execute(
        "SELECT * FROM list_entries WHERE listed ORDER BY name_key, id"
    ):
        lists[row["list_name"]].append(
            ListEntry(
                name=row["name"],
                also_called=_other_names(texts[row["id"]], row["name_key"]),
                description=row["description"],
                curator_may_use=bool(row["curator_may_use"]),
                from_files=bool(row["from_files"]),
                count=works[row["id"]],
                searches=searches[row["id"]],
            )
        )
    return lists


def _other_names(texts: EntryTexts, shown: str) -> tuple[str, ...]:
    """Return the names that mean an entry beside the one that shows. One whose language
    is not known only tells what it was called before."""
    return tuple(
        one.text
        for language, one in texts.names.items()
        if language != NOT_KNOWN and name_key(one.text) != shown
    )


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
    found = find_entries(connection, list_name, [name]).get(name_key(name))
    return found if found is not None and found.listed else None


def entry_names(connection: sqlite3.Connection, list_name: ListName) -> dict[int, str]:
    """Return the names of a list in their order, by the IDs of the entries."""
    return dict(
        connection.execute(
            "SELECT id, name FROM list_entries WHERE list_name = ? AND listed"
            " ORDER BY name_key, id",
            (list_name,),
        ).fetchall()
    )


def describe_entry(
    connection: sqlite3.Connection,
    entry: Entry,
    description: str | None,
    curator_may_use: bool | None,
) -> None:
    """Change what an entry says in the language of the catalog, and whether the Curator
    may use it. None leaves it as it is. The entry is the user's now."""
    if description is not None:
        say(connection, entry.id, description, USER)
    connection.execute(
        "UPDATE list_entries SET curator_may_use = coalesce(?, curator_may_use),"
        " by_user = 1 WHERE id = ?",
        (curator_may_use, entry.id),
    )


def say(
    connection: sqlite3.Connection, entry_id: int, description: str, origin: Origin
) -> None:
    """Change what belongs in an entry, in the language of the catalog. A sentence that
    shows already is left alone, also one in another language."""
    (shown,) = connection.execute(
        "SELECT description FROM list_entries WHERE id = ?", (entry_id,)
    ).fetchone()
    if description != shown:
        language = shown_language(connection)
        change_text(
            connection, entry_id, "sentence", language, Text(description, origin)
        )

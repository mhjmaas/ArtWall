"""The entries of the lists, and how many artworks and saved searches use each."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import NamedTuple, get_args

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, starter_entries
from artwall.catalog.lists.ids import go_on_as, insert_entry
from artwall.core.text import tidy_name

LIST_NAMES: tuple[ListName, ...] = get_args(ListName)


@dataclass(frozen=True)
class ListEntry:
    """A style, tag, or collection to choose from, with how much uses it."""

    name: str
    # What belongs here, in a sentence; empty when the user has not said.
    description: str
    curator_may_use: bool
    # It came from sidecars or keywords in the pictures.
    from_files: bool
    count: int
    searches: int


class Listed(NamedTuple):
    """An entry that a list shows, by its hidden ID, and how the list spells it."""

    id: int
    name: str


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
    description: str = "",
    from_files: bool = False,
    by_user: bool = False,
) -> bool:
    """Add a name to a list unless it has one like it, and tell whether it did.

    A name from the files starts switched off, so that only the user adds works to
    it. One that a user made is theirs, which a proposal of the Curator never undoes.
    One that a user adds again is back, also for newly scanned files. It is a new entry
    with another ID, but what was taken off a work under its name stays off.
    """
    if not name_key(name):
        return False
    known = connection.execute(
        "SELECT id, listed FROM list_entries WHERE list_name = ? AND name_key = ?",
        (list_name, name_key(name)),
    ).fetchone()
    if known is not None and known["listed"]:
        return False
    if known is not None:
        connection.execute("DELETE FROM list_entries WHERE id = ?", (known["id"],))
    added = insert_entry(
        connection,
        list_name,
        name,
        listed=True,
        description=description,
        curator_may_use=not from_files,
        from_files=from_files,
        by_user=by_user,
    )
    if known is not None:
        go_on_as(connection, known["id"], added)
    if not from_files:
        forget_earlier_name(connection, list_name, name)
    return True


def add_starter_entries(connection: sqlite3.Connection) -> int:
    """Add the starter entries that are missing, and return how many there were."""
    return sum(
        add_entry(connection, list_name, name, description=description)
        for list_name, entries in starter_entries().items()
        for name, description in entries.items()
    )


def add_names_of_new_works(
    connection: sqlite3.Connection, records: Iterable[ArtworkRecord]
) -> None:
    """Give every style, tag, and collection of new works an entry in the lists. Of the
    spellings of a new one, the most used becomes its name."""
    spellings: dict[ListName, defaultdict[str, Counter[str]]] = {
        list_name: defaultdict(Counter) for list_name in LIST_NAMES
    }
    for record in records:
        for list_name, names in (
            ("style", (record.style,) if record.style else ()),
            ("tag", record.tags),
            ("collection", record.collections),
        ):
            # One work counts once, with its first spelling.
            first = {name_key(name): tidy_name(name) for name in reversed(names)}
            for key, name in first.items():
                spellings[list_name][key][name] += 1
    for list_name, found in spellings.items():
        for counts in found.values():
            _add_from_work(connection, list_name, counts.most_common(1)[0][0])


def add_names_in_use(connection: sqlite3.Connection) -> None:
    """List the entries that artworks have but no list shows, such as those of a work
    that returned, which may have been removed as unused meanwhile."""
    for list_name, name in connection.execute(
        "SELECT list_name, name FROM list_entries WHERE NOT listed AND ("
        "id IN (SELECT style_id FROM artworks WHERE style_id IS NOT NULL)"
        " OR EXISTS (SELECT 1 FROM artwork_entries"
        " JOIN artworks ON number = work"
        " WHERE entry_id = list_entries.id AND NOT taken_off))"
    ).fetchall():
        _add_from_work(connection, list_name, name)


def _add_from_work(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> None:
    add_entry(connection, list_name, name, from_files=list_name != "style")


def read_entries(
    connection: sqlite3.Connection, works: Counter[int], searches: Counter[int]
) -> dict[ListName, list[ListEntry]]:
    """Return the entries of every list in the order of their names, with how many
    artworks and saved searches have each, by its ID."""
    lists: dict[ListName, list[ListEntry]] = {name: [] for name in LIST_NAMES}
    for row in connection.execute(
        "SELECT * FROM list_entries WHERE listed ORDER BY name_key, name"
    ):
        lists[row["list_name"]].append(
            ListEntry(
                name=row["name"],
                description=row["description"],
                curator_may_use=bool(row["curator_may_use"]),
                from_files=bool(row["from_files"]),
                count=works[row["id"]],
                searches=searches[row["id"]],
            )
        )
    return lists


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
) -> Listed | None:
    """Return the entry of a list with this name, or None if it is not there."""
    row = connection.execute(
        "SELECT id, name FROM list_entries"
        " WHERE list_name = ? AND name_key = ? AND listed",
        (list_name, name_key(name)),
    ).fetchone()
    return None if row is None else Listed(*row)


def entry_names(connection: sqlite3.Connection, list_name: ListName) -> dict[int, str]:
    """Return the names of a list in their order, by the IDs of the entries."""
    return dict(
        connection.execute(
            "SELECT id, name FROM list_entries WHERE list_name = ? AND listed"
            " ORDER BY name_key, name",
            (list_name,),
        ).fetchall()
    )


def describe_entry(
    connection: sqlite3.Connection,
    list_name: ListName,
    name: str,
    description: str | None,
    curator_may_use: bool | None,
) -> bool:
    """Change what an entry says and whether the Curator may use it, or tell that
    there is no such entry. None leaves it as it is. The entry is the user's now."""
    found = connection.execute(
        "UPDATE list_entries SET description = coalesce(?, description),"
        " curator_may_use = coalesce(?, curator_may_use), by_user = 1"
        " WHERE list_name = ? AND name_key = ? AND listed",
        (description, curator_may_use, list_name, name_key(name)),
    ).rowcount
    return bool(found)

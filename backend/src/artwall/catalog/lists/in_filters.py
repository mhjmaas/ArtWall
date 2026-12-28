"""What a filter calls an entry, also when two show the same name.

A filter has the name that shows. When that leads to another entry in any language that
Artwall can be in, "~" and the ID of the entry stand behind it, as in "haven~45". It is
read first as a name, so that a name that ends in such a number is still one, and only
then as a name with an ID.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence

from artwall.artworks.name_filters import value_of
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.catalog.lists.ids import Entry, find_entries
from artwall.languages.offered import OFFERED

# The browser has the same in lib/nameFilters.ts. More digits are no ID of SQLite.
_WITH_ID = re.compile(r"(.+)~([1-9][0-9]{0,17})", re.DOTALL)


def find_in_filter(
    connection: sqlite3.Connection, kind: EntryType, names: Iterable[str]
) -> dict[str, Entry]:
    """Return the entries that the names in a filter mean, by the keys of those names. An
    ID counts whatever the entry is called now, and when it is gone, the name before it
    does."""
    keys = {name_key(name) for name in names}
    found = _find_names(connection, kind, keys)
    marked = {
        key: match
        for key in keys - found.keys()
        if (match := _WITH_ID.fullmatch(key)) is not None
    }
    if marked:
        by_id = _find_ids(connection, kind, (int(one[2]) for one in marked.values()))
        by_name = _find_names(connection, kind, (one[1] for one in marked.values()))
        for key, match in marked.items():
            entry = by_id.get(int(match[2])) or by_name.get(name_key(match[1]))
            if entry is not None:
                found[key] = entry
    return found


def _find_names(
    connection: sqlite3.Connection, kind: EntryType, names: Iterable[str]
) -> dict[str, Entry]:
    return find_entries(connection, kind, names, with_earlier=True, to_filter=True)


def _find_ids(
    connection: sqlite3.Connection, kind: EntryType, ids: Iterable[int]
) -> dict[int, Entry]:
    return {
        entry_id: Entry(entry_id, name, bool(listed))
        for entry_id, name, listed in connection.execute(
            "SELECT id, name, listed FROM list_entries WHERE list_name = ?"
            " AND id IN (SELECT value FROM json_each(?))",
            (kind, json.dumps(list(ids))),
        )
    }


def ids_in_filter(
    connection: sqlite3.Connection, kind: EntryType, names: Iterable[str]
) -> list[int]:
    """Return the IDs of the entries that the names in a filter mean, each once."""
    found = find_in_filter(connection, kind, names)
    return list(dict.fromkeys(one.id for one in found.values()))


def names_in_filter(
    connection: sqlite3.Connection, kind: EntryType, names: Mapping[int, str]
) -> dict[int, str]:
    """Return what a filter calls entries, by their IDs, from the names that they show.

    A name that would mean another entry in any of the languages gets the ID too, so that
    an address still finds the same after Artwall was switched."""
    called = dict(names)
    shared = _shared_names(connection, kind, names.values())
    if not shared:
        return called
    meant = [
        find_entries(
            connection, kind, shared, with_earlier=True, to_filter=True, language=one
        )
        for one in OFFERED
    ]
    left = {
        entry_id: f"{name}~{entry_id}"
        for entry_id, name in names.items()
        if (key := name_key(name)) in shared
        and any(found[key].id != entry_id for found in meant)
    }
    while left:
        called.update(left)
        # Something can have the whole of it as its name, which goes first.
        taken = _find_names(connection, kind, left.values())
        left = {
            entry_id: f"{name}~{entry_id}"
            for entry_id, name in left.items()
            if name_key(name) in taken
        }
    return called


def _shared_names(
    connection: sqlite3.Connection, kind: EntryType, names: Iterable[str]
) -> set[str]:
    """Return the keys of those names that more than one entry has, in any language."""
    return {
        key
        for (key,) in connection.execute(
            "SELECT entry_texts.name_key FROM entry_texts"
            " JOIN list_entries ON id = entry_id WHERE part = 'name' AND list_name = ?"
            " AND entry_texts.name_key IN (SELECT value FROM json_each(?))"
            " GROUP BY entry_texts.name_key HAVING count(DISTINCT entry_id) > 1",
            (kind, json.dumps([name_key(name) for name in names])),
        )
    }


def filter_values(
    connection: sqlite3.Connection, kind: EntryType, names: Mapping[int, str]
) -> dict[int, str]:
    """Return the same as an address has it."""
    called = names_in_filter(connection, kind, names)
    return {entry_id: value_of(kind, name) for entry_id, name in called.items()}


def values_of_entries(
    connection: sqlite3.Connection, entry_ids: Iterable[int]
) -> dict[int, str]:
    """Return what an address has for entries of any kind, by their IDs."""
    return {
        entry_id: value
        for kind, names in _by_kind(connection, entry_ids).items()
        for entry_id, value in filter_values(connection, kind, names).items()
    }


def values_on_works(
    connection: sqlite3.Connection, rows: Sequence[sqlite3.Row]
) -> dict[int, dict[str, dict[str, str]]]:
    """Return what an address has for the artist, style, tags, and collections of works,
    where that is more than the name, by what they are and their names. The rows have at
    least the number of a work, and the IDs of its artist and style. The keys are the
    numbers. When a work has two of one name, the name stands for the one that needs no
    ID, or else for the older one."""
    on_works = {
        row["number"]: {row["artist_id"], row["style_id"]} - {None} for row in rows
    }
    for work, entry_id in connection.execute(
        "SELECT work, entry_id FROM artwork_entries"
        " WHERE work IN (SELECT value FROM json_each(?)) AND NOT taken_off",
        (json.dumps(list(on_works)),),
    ):
        on_works[work].add(entry_id)
    every = _by_kind(connection, set[int]().union(*on_works.values()))
    found: dict[int, dict[str, dict[str, str]]] = {work: {} for work in on_works}
    for kind, names in every.items():
        values = filter_values(connection, kind, names)
        for work, entry_ids in on_works.items():
            told: dict[str, str] = {}
            for one in sorted(entry_ids & names.keys()):
                plain = value_of(kind, names[one])
                if values[one] == plain:
                    told[names[one]] = plain
                told.setdefault(names[one], values[one])
            marked = {
                name: value
                for name, value in told.items()
                if value != value_of(kind, name)
            }
            if marked:
                found[work][kind] = marked
    return found


def _by_kind(
    connection: sqlite3.Connection, entry_ids: Iterable[int]
) -> dict[EntryType, dict[int, str]]:
    """Return the names that entries show, by what they are."""
    found: defaultdict[EntryType, dict[int, str]] = defaultdict(dict)
    for entry_id, kind, name in connection.execute(
        "SELECT id, list_name, name FROM list_entries"
        " WHERE id IN (SELECT value FROM json_each(?))",
        (json.dumps(list(entry_ids)),),
    ):
        found[kind][entry_id] = name
    return found


def looks_marked(name: str) -> bool:
    """Tell whether a name in a filter ends as one with an ID does. Only what it finds
    tells whether it is one."""
    return _WITH_ID.fullmatch(name) is not None

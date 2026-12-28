"""What the names in the filters are called now. An address keeps finding what it found
after a switch to another language, and the page goes on with the names that show."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Mapping
from functools import partial

from artwall.artworks.name_filters import filter_value, filtered_name
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.catalog.filters.active import ActiveFilters
from artwall.catalog.lists.ids import Entry, find_entries

Renamed = dict[str, dict[str, str]]
"""The values of filters that have another name now, with that one, by the parameters of
an address."""

_STORED = "sidecar:"


def renamed_filters(connection: sqlite3.Connection, filters: ActiveFilters) -> Renamed:
    """Return what the artists, styles, tags, and stored collections in the filters are
    called now, where that is something else."""
    collections = [one for one in filters.collections if one.startswith(_STORED)]
    every = {
        "artist": _renamed(
            connection,
            "artist",
            {value: filtered_name(value) for value in filters.artists},
            partial(filter_value, "artist"),
        ),
        "style": _renamed(
            connection,
            "style",
            {value: filtered_name(value) for value in filters.styles},
            partial(filter_value, "style"),
        ),
        "tag": _renamed(connection, "tag", {one: one for one in filters.tags}, str),
        "collection": _renamed(
            connection,
            "collection",
            {value: value.removeprefix(_STORED) for value in collections},
            _STORED.__add__,
        ),
    }
    return {parameter: names for parameter, names in every.items() if names}


def _renamed(
    connection: sqlite3.Connection,
    kind: EntryType,
    asked: Mapping[str, str | None],
    value_of: Callable[[str], str],
) -> dict[str, str]:
    """Return the values that filter by names of one kind now, by those that do so as
    asked. Another spelling of a name is no other name. A name by which the filter would
    find another entry is left out, because the one that was asked still finds its own."""
    names = {value: name for value, name in asked.items() if name}
    meant = _find(connection, kind, names.values())
    by_shown = _find(connection, kind, [one.name for one in meant.values()])
    now = {}
    for value, name in names.items():
        entry = meant.get(name_key(name))
        if entry is None or name_key(entry.name) == name_key(name):
            continue
        if by_shown[name_key(entry.name)].id == entry.id:
            now[value] = value_of(entry.name)
    return now


def _find(
    connection: sqlite3.Connection, kind: EntryType, names: Iterable[str]
) -> dict[str, Entry]:
    """Return what names mean in a filter."""
    return find_entries(connection, kind, names, with_earlier=True, to_filter=True)

"""What the names in the filters are called now. An address keeps finding what it found
after a switch to another language, and the page goes on with the names that show."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import get_args

from artwall.artworks.name_filters import STORED, name_of
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.catalog.filters.active import ActiveFilters
from artwall.catalog.lists.in_filters import (
    filter_values,
    find_in_filter,
    looks_marked,
)

ByParameter = dict[str, dict[str, str]]
"""Something about the values of filters, by the parameters of an address."""


@dataclass(frozen=True)
class NamesOfFilters:
    """What the values in the filters are called."""

    renamed: ByParameter
    """The values that are written in another way now, with that one."""
    called: ByParameter
    """The names of those that end as one with an ID does, as they are written now."""


def names_of_filters(
    connection: sqlite3.Connection, filters: ActiveFilters
) -> NamesOfFilters:
    """Return what the artists, styles, tags, and stored collections in the filters are
    called now. Another spelling of a name is no other name."""
    asked: Mapping[EntryType, Sequence[str]] = {
        "artist": filters.artists,
        "style": filters.styles,
        "tag": filters.tags,
        "collection": [one for one in filters.collections if one.startswith(STORED)],
    }
    renamed: defaultdict[str, dict[str, str]] = defaultdict(dict)
    called: defaultdict[str, dict[str, str]] = defaultdict(dict)
    for kind in get_args(EntryType):
        names = {value: name for value in asked[kind] if (name := name_of(kind, value))}
        found = find_in_filter(connection, kind, names.values())
        values = filter_values(
            connection, kind, {one.id: one.name for one in found.values()}
        )
        for value, name in names.items():
            entry = found.get(name_key(name))
            now = value if entry is None else values[entry.id]
            if name_key(name_of(kind, now) or "") == name_key(name):
                now = value
            else:
                renamed[kind][value] = now
            if looks_marked(name_of(kind, now) or ""):
                called[kind][now] = name if entry is None else entry.name
    return NamesOfFilters(dict(renamed), dict(called))

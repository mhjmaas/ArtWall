"""How addresses and saved searches write the artists and styles that they filter by, and
the tags and collections.

Each value is a name, or stands for the works without one. The frontend writes them in
the same way in lib/nameFilters.ts. An old address can have words in their place, which
present_values turns into values before anything else here reads them.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType

NONE = "~none"
"""Stands for the works that have no artist, or no style."""

# Comes before a name that would mean something else by itself.
_LITERALLY = "~~"

STORED = "sidecar:"
"""Comes before the name of a collection of the lists, unlike before a saved search."""

SAVED_SEARCH = "saved-search:"
"""Comes before the name of a saved search, which is a collection too."""

NameField = Literal["artist", "style"]

# What stood for the works without a name before there were codes. Old addresses work
# for good, so these stay.
_OLD_WORDS: dict[NameField, str] = {
    "artist": "Artist unknown",
    "style": "No style yet",
}


def filter_value(field: NameField, name: str) -> str:
    """Return what filters by this very name."""
    if name.startswith("~") or _is_old_word(field, name):
        return _LITERALLY + name
    return name


def filtered_name(value: str) -> str | None:
    """Return the name that a value filters by, or None for works without one. It
    takes the old words for a name, so it reads only what present_values returned."""
    return None if value == NONE else value.removeprefix(_LITERALLY)


def value_of(kind: EntryType, name: str) -> str:
    """Return what an address has for the name of an entry."""
    match kind:
        case "artist" | "style":
            return filter_value(kind, name)
        case "collection":
            return STORED + name
        case "tag":
            return name


def name_of(kind: EntryType, value: str) -> str | None:
    """Return the name that an address has for an entry, or None for works without
    one."""
    match kind:
        case "artist" | "style":
            return filtered_name(value)
        case "collection":
            return value.removeprefix(STORED)
        case "tag":
            return value


def present_values(field: NameField, values: Iterable[str]) -> list[str]:
    """Return values without the old words. Those also found the works that have the
    very words as a name, so they become two values."""
    present: dict[str, None] = {}
    for value in values:
        if _is_old_word(field, value):
            present[NONE] = None
            present[filter_value(field, value)] = None
        else:
            present[value] = None
    return list(present)


def filtered_keys(field: NameField, values: Iterable[str]) -> list[str]:
    """Return the keys of the names to filter by, which is empty for works without."""
    names = [filtered_name(value) for value in present_values(field, values)]
    keys = [(name, name_key(name or "")) for name in names]
    return [key for name, key in keys if key or name is None]


def _is_old_word(field: NameField, value: str) -> bool:
    return name_key(value) == name_key(_OLD_WORDS[field])

"""Giving styles, tags, and collections the names that their entries show, whichever name
in any language was given for them."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Iterable, Mapping
from dataclasses import replace
from typing import TypeVar

from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.entries import find_entry
from artwall.catalog.saving.curation import Curation

T = TypeVar("T")


def shown_names(
    connection: sqlite3.Connection,
    list_name: ListName,
    names: Iterable[str],
    kept: Collection[str] = (),
) -> dict[str, str]:
    """Return the names that show, by those that were given. One that the list does not
    have stays as it is, and so do those that are to be kept."""
    shown = {}
    for name in names:
        entry = None if name in kept else find_entry(connection, list_name, name)
        shown[name] = name if entry is None else entry.name
    return shown


def by_shown_name(values: Mapping[str, T], shown: Mapping[str, str]) -> dict[str, T]:
    """Return what belongs to names that were given, by the names that show."""
    return {shown.get(name, name): value for name, value in values.items()}


def in_shown_names(connection: sqlite3.Connection, curation: Curation) -> Curation:
    """Return what the Curator found with the names that show now. It may have read the
    lists before Artwall was switched to another language."""
    fields = dict(curation.fields)
    if "style" in fields:
        style, origin = fields["style"]
        [name] = shown_names(connection, "style", [str(style)]).values()
        fields["style"] = (name, origin)
    tags = shown_names(connection, "tag", curation.tags)
    collections = shown_names(connection, "collection", curation.collections)
    return replace(
        curation,
        fields=fields,
        tags=by_shown_name(curation.tags, tags),
        collections=by_shown_name(curation.collections, collections),
    )

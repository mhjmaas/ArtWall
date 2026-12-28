"""Options that are a name with how many artworks have it, and the counts of the
artists, styles, kinds, and curation statuses."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import get_args

from artwall.artworks.name_filters import NONE, NameField
from artwall.artworks.name_order import in_name_order
from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.artworks.starter_lists import EntryType
from artwall.catalog.filters.conditions import has_status
from artwall.catalog.lists.in_filters import filter_values
from artwall.catalog.lists.on_works import all_names
from artwall.catalog.lists.same_names import OtherName, told_apart

NamesBeside = Mapping[int, Mapping[str, str]]
"""The other names of entries by language, as names_beside returns them."""


@dataclass(frozen=True)
class EntryNames:
    """What the options of one kind are called, by the IDs of the entries."""

    shown: Mapping[int, str]
    """In the order of the names."""
    values: Mapping[int, str]
    beside: NamesBeside
    apart: Mapping[int, OtherName | None]


def read_entry_names(
    connection: sqlite3.Connection, kind: EntryType, beside: NamesBeside
) -> EntryNames:
    """Return what every entry of a kind that works can have is called."""
    names = in_name_order(all_names(connection, kind))
    return EntryNames(
        shown=names,
        values=filter_values(connection, kind, names),
        beside=beside,
        apart=told_apart(connection, kind),
    )


@dataclass(frozen=True)
class NameOption:
    """A name to filter by, with the number of artworks.

    It is None for the artworks without one. Periods, kinds, and statuses are codes."""

    name: str | None
    count: int


@dataclass(frozen=True)
class EntryOption(NameOption):
    """An artist, a style, or a tag, which can have other names than the one that
    shows."""

    # What an address has to filter by it.
    value: str
    # By their languages, to find it by.
    also_called: Mapping[str, str] = field(default_factory=dict)
    # What tells it apart from another option that has the same name.
    other_name: OtherName | None = None


@dataclass(frozen=True)
class EntryChoice:
    """An entry of a list to choose, also one without artworks."""

    name: str
    also_called: Mapping[str, str]


@dataclass(frozen=True)
class CurationCounts:
    """Every kind and every filter for the status in order, also without works."""

    kinds: list[NameOption]
    statuses: list[NameOption]


def count_curation(connection: sqlite3.Connection) -> CurationCounts:
    """Count the artworks of every kind and status."""
    kinds, statuses = get_args(ArtworkKind), get_args(StatusFilter)
    of_statuses = [has_status([status]) for status in statuses]
    # One pass, without the sorting that grouping by them would take.
    sums = [
        *("SUM(kind = ?)" for _ in kinds),
        *(f"SUM({one.sql})" for one in of_statuses),
    ]
    row = connection.execute(
        f"SELECT {', '.join(sums)} FROM artworks",
        (*kinds, *(value for one in of_statuses for value in one.values)),
    ).fetchone()
    # Without artworks, every sum is NULL.
    counts = [count or 0 for count in row]
    kind_counts, status_counts = counts[: len(kinds)], counts[len(kinds) :]
    return CurationCounts(
        kinds=[
            NameOption(kind, count)
            for kind, count in zip(kinds, kind_counts, strict=True)
        ],
        statuses=[
            NameOption(status, count)
            for status, count in zip(statuses, status_counts, strict=True)
        ],
    )


def entry_options(names: EntryNames, works: Mapping[int, int]) -> list[EntryOption]:
    """Return the entries that artworks have, in the order of their names."""
    return [
        EntryOption(
            name,
            works[entry_id],
            names.values[entry_id],
            names.beside.get(entry_id, {}),
            names.apart.get(entry_id),
        )
        for entry_id, name in names.shown.items()
        if works.get(entry_id)
    ]


def artist_or_style_options(
    connection: sqlite3.Connection, kind: NameField, beside: NamesBeside
) -> list[EntryOption]:
    """Return the artists or the styles that artworks have, with the works without one as
    the last."""
    works: dict[int | None, int] = dict(
        connection.execute(
            f"SELECT {kind}_id, COUNT(*) FROM artworks GROUP BY {kind}_id"
        ).fetchall()
    )
    without = works.pop(None, 0)
    options = entry_options(read_entry_names(connection, kind, beside), works)
    return [*options, EntryOption(None, without, NONE)] if without else options


def entry_choices(names: Mapping[int, str], beside: NamesBeside) -> list[EntryChoice]:
    """Return the entries of a list to choose from, in the order of the names."""
    return [
        EntryChoice(name, beside.get(entry_id, {})) for entry_id, name in names.items()
    ]

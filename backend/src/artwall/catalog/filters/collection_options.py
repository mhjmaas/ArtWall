"""The options that show a picture: the favorites and the collections, each with one of
its artworks as the cover."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field

from artwall.catalog.filters.name_options import NamesBeside, read_entry_names
from artwall.catalog.lists.on_works import all_names, entries_of_matches
from artwall.catalog.lists.same_names import OtherName
from artwall.catalog.queries import MatchSummary
from artwall.catalog.wall.sections import EVERY_WORK


@dataclass(frozen=True)
class Cover:
    """The artwork whose picture stands for an option."""

    id: str
    sha256: str


@dataclass(frozen=True)
class OptionSummary:
    """How many artworks an option holds, and one of them to show."""

    count: int
    cover: Cover | None


@dataclass(frozen=True)
class CollectionOption(OptionSummary):
    """A source-qualified collection."""

    source: str
    name: str
    # What an address has to filter by it.
    value: str
    # The names in other languages of one that is stored, to find it by.
    also_called: Mapping[str, str] = field(default_factory=dict)
    # What tells it apart from another stored one that has the same name.
    other_name: OtherName | None = None


def with_cover(connection: sqlite3.Connection, matches: MatchSummary) -> OptionSummary:
    """Return how many artworks match, with the first of them as the cover."""
    row = connection.execute(
        "SELECT id, sha256 FROM artworks WHERE catalog_order = ?",
        (matches.first_order,),
    ).fetchone()
    return OptionSummary(
        count=matches.count,
        cover=None if row is None else Cover(row["id"], row["sha256"]),
    )


def stored_collections(
    connection: sqlite3.Connection, works: Counter[int], beside: NamesBeside
) -> list[CollectionOption]:
    """Return the collections that artworks have, by name."""
    covers = _distinct_covers(_possible_covers(connection))
    options = []
    names = read_entry_names(connection, "collection", beside)
    for entry_id, name in names.shown.items():
        if entry_id not in covers:
            continue
        summary = with_cover(
            connection, MatchSummary(works[entry_id], covers[entry_id])
        )
        options.append(
            CollectionOption(
                source="sidecar",
                name=name,
                value=names.values[entry_id],
                count=summary.count,
                cover=summary.cover,
                also_called=beside.get(entry_id, {}),
                other_name=names.apart.get(entry_id),
            )
        )
    return options


def _possible_covers(connection: sqlite3.Connection) -> dict[int, list[int]]:
    """Return the artworks that can be the cover of each collection: the first one of
    every set of collections that artworks share."""
    names = all_names(connection, "collection")
    first_of_set: dict[tuple[int, ...], int] = {}
    for order, entry_ids in entries_of_matches(connection, EVERY_WORK):
        those = tuple(one for one in entry_ids if one in names)
        first_of_set.setdefault(those, order)
    candidates: defaultdict[int, list[int]] = defaultdict(list)
    for entry_ids, order in first_of_set.items():
        for entry_id in entry_ids:
            candidates[entry_id].append(order)
    return candidates


def _distinct_covers(candidates: dict[int, list[int]]) -> dict[int, int]:
    """Give each collection its first artwork that is not another one's cover.

    Those with the least to choose from go first, and fall back on their very first.
    """
    covers: dict[int, int] = {}
    used: set[int] = set()
    for entry_id in sorted(candidates, key=lambda one: (len(candidates[one]), one)):
        orders = candidates[entry_id]
        covers[entry_id] = next((one for one in orders if one not in used), orders[0])
        used.add(covers[entry_id])
    return covers

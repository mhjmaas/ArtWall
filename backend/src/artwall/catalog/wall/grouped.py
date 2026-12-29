"""The wall in groups other than the folders, where a work can hang in several."""

from __future__ import annotations

import sqlite3
import threading
from array import array
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import accumulate, chain

from artwall.catalog.files.chosen import chosen_folders, folders_of_search
from artwall.catalog.filters.active import (
    ActiveFilters,
)
from artwall.catalog.filters.conditions import Condition
from artwall.catalog.lists.other_languages import other_languages
from artwall.catalog.lists.same_names import OtherName, told_apart
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.wall.grouping import (
    Group,
    Grouping,
    group_works,
    matching_orders,
)
from artwall.catalog.wall.sections import WallSection

_KEPT_WALLS = 8


@dataclass(frozen=True)
class GroupedWall:
    """What hangs where: the catalog order of the work in every place."""

    # What the sections are, which can be the folders of the saved search that is open.
    grouping: Grouping
    sections: list[WallSection]
    orders: array[int]
    works: int

    def place_of(self, order: int, section: str | None = None) -> int | None:
        """Return where a work hangs, first or in this section. None when it hangs
        nowhere, or not in that section any more."""
        if section is None:
            return self._find(order, 0, len(self.orders))
        starts = accumulate((one.count for one in self.sections), initial=0)
        for one, start in zip(self.sections, starts, strict=False):
            if one.key == section:
                return self._find(order, start, start + one.count)
        return None

    def _find(self, order: int, start: int, end: int) -> int | None:
        try:
            return self.orders.index(order, start, end)
        except ValueError:
            return None


class GroupedWalls:
    """Work out grouped walls, and keep the latest for the batches that follow."""

    def __init__(self, saved_searches: SavedSearchStore) -> None:
        self._saved_searches = saved_searches
        self._walls: OrderedDict[tuple[object, ...], GroupedWall] = OrderedDict()
        # Who asks for a wall that is being worked out waits for it.
        self._lock = threading.Lock()

    def read(
        self,
        connection: sqlite3.Connection,
        filters: ActiveFilters,
        grouping: Grouping,
    ) -> GroupedWall | None:
        """Return the wall of the snapshot that the connection is reading, or None
        when it hangs in catalog order."""
        if grouping == "collection" and folders_of_search(
            connection, filters, self._saved_searches
        ):
            grouping = "folder"
        folders = chosen_folders(connection, filters, self._saved_searches)
        if grouping == "folder" and not folders:
            return None
        key = self._key(connection, filters, grouping)
        with self._lock:
            wall = self._walls.get(key)
            if wall is None:
                groups = group_works(
                    connection, filters, grouping, folders, self._saved_searches
                )
                entry_ids = [one.entry_id for one in groups if one.entry_id is not None]
                languages = other_languages(connection, entry_ids)
                wall = _hang(grouping, groups, languages, _apart(connection, grouping))
                self._walls[key] = wall
            self._walls.move_to_end(key)
            while len(self._walls) > _KEPT_WALLS:
                self._walls.popitem(last=False)
            return wall

    def _key(
        self,
        connection: sqlite3.Connection,
        filters: ActiveFilters,
        grouping: Grouping,
    ) -> tuple[object, ...]:
        """Tell walls apart, also by what changes without a new snapshot."""
        favorites: tuple[int, ...] = ()
        if grouping == "collection" or filters.favorite is not None:
            favorites = tuple(matching_orders(connection, Condition("favorite = 1")))
        searches = ""
        if grouping == "collection" or filters.collections:
            searches = repr(self._saved_searches.stored(connection))
        version = snapshot_version(connection)
        return version, grouping, repr(filters), favorites, searches


def _apart(
    connection: sqlite3.Connection, grouping: Grouping
) -> Mapping[int, OtherName | None]:
    """Return what tells sections of the same name apart, by the IDs of their entries."""
    return {} if grouping in ("folder", "year") else told_apart(connection, grouping)


def _hang(
    grouping: Grouping,
    groups: list[Group],
    languages: Mapping[int, str],
    apart: Mapping[int, OtherName | None],
) -> GroupedWall:
    return GroupedWall(
        grouping=grouping,
        sections=[
            WallSection(
                group.key,
                group.name,
                len(group.orders),
                languages.get(group.entry_id or 0),
                apart.get(group.entry_id or 0),
            )
            for group in groups
        ],
        orders=array("i", chain.from_iterable(one.orders for one in groups)),
        works=len(set(chain.from_iterable(one.orders for one in groups))),
    )

"""Which works belong together when the wall is grouped by more than its folders."""

from __future__ import annotations

import sqlite3
from array import array
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from functools import lru_cache
from itertools import chain
from typing import Literal

from artwall.artworks.name_filters import filtered_keys
from artwall.artworks.periods import PERIODS
from artwall.artworks.search_text import name_key, searchable
from artwall.artworks.wall_order import folder_key, natural_key
from artwall.catalog.active_filters import (
    ActiveFilters,
    filter_condition,
    saved_filters,
)
from artwall.catalog.codec import string_list
from artwall.catalog.collection_filters import parse_collection_filters
from artwall.catalog.conditions import Condition, all_of
from artwall.catalog.files.chosen import first_places
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.core.text import tidy_name

Grouping = Literal["folder", "style", "artist", "year", "tag", "collection"]
"""What the sections of the wall are."""

REPEATING: frozenset[Grouping] = frozenset({"tag", "collection"})
"""The groupings in which a work hangs in every section that it belongs to."""

# Of the Favorites, which is no source of a collection with a name.
_FAVORITES_KEY = "favorites"
# Of the works without an artist, a style, a tag, or a collection. No name has it.
_NONE_KEY = ""

# The names that one work has, each with the key that its spellings share. Groups that
# are the same in every language have None, and the browser has words for their key.
_Names = Sequence[tuple[str, str | None]]
_WITHOUT: _Names = ((_NONE_KEY, None),)


class Group:
    """The works of one section while they are found, and how its name is written."""

    def __init__(self) -> None:
        self.orders: array[int] = array("i")
        self.spellings: Counter[str | None] = Counter()

    @property
    def name(self) -> str | None:
        """The most common spelling, or None when only its key tells what it is."""
        return self.spellings.most_common(1)[0][0]


Groups = dict[str, Group]


def group_works(
    connection: sqlite3.Connection,
    filters: ActiveFilters,
    grouping: Grouping,
    folders: Sequence[str],
    saved_searches: SavedSearchStore,
) -> Groups:
    """Put every match in its groups, by their keys and in the order of the wall.

    With folders to hang in, that is the order of the first place inside them."""
    matching = filter_condition(connection, filters, saved_searches)
    places = first_places(connection, folders) if folders else {}
    if grouping == "folder":
        orders = set(matching_orders(connection, matching))
        inside = {order: path for order, path in places.items() if order in orders}
        return _by_picked_folder(inside, folders)
    if grouping == "collection":
        groups = _by_collection(connection, matching, filters, saved_searches)
    else:
        groups = _by_details(connection, matching, filters, grouping)
    if places:
        rank = {order: place for place, order in enumerate(places)}
        for group in groups.values():
            group.orders = array("i", sorted(group.orders, key=rank.__getitem__))
    return groups


def matching_orders(connection: sqlite3.Connection, matching: Condition) -> list[int]:
    rows = connection.execute(
        f"SELECT catalog_order FROM artworks WHERE {matching.sql}", matching.values
    )
    return sorted(order for (order,) in rows)


def _gather(
    connection: sqlite3.Connection,
    matching: Condition,
    column: str,
    names_of: Callable[[str | None], _Names],
) -> Groups:
    """Put every match in the groups that its value of the column names."""
    groups: defaultdict[str, Group] = defaultdict(Group)
    rows = connection.execute(
        f"SELECT catalog_order, {column} FROM artworks WHERE {matching.sql}"
        " ORDER BY catalog_order",
        matching.values,
    )
    # Works share most of their values.
    read = lru_cache(maxsize=10_000)(names_of)
    for order, value in rows:
        for key, name in read(value):
            group = groups[key]
            group.orders.append(order)
            group.spellings[name] += 1
    return dict(groups)


def _by_details(
    connection: sqlite3.Connection,
    matching: Condition,
    filters: ActiveFilters,
    grouping: Grouping,
) -> Groups:
    """Group by what is stored with each work, and by the picked names alone when
    the filters pick some."""
    if grouping == "year":
        groups = _gather(
            connection, matching, "period", lambda one: ((one or "", None),)
        )
        return {period: groups[period] for period in PERIODS if period in groups}
    if grouping == "tag":
        groups = _gather(connection, matching, "tags", _tag_names)
        return _in_order(groups, [key for key in map(name_key, filters.tags) if key])
    if grouping == "artist":
        groups = _gather(connection, matching, "artist", _one)
        return _in_order(groups, filtered_keys("artist", filters.artists))
    groups = _gather(connection, matching, "style", _one)
    return _in_order(groups, filtered_keys("style", filters.styles))


def _one(name: str | None) -> _Names:
    return ((name_key(name), tidy_name(name)),) if name else _WITHOUT


def _tag_names(tags: str | None) -> _Names:
    names = {name_key(tag): tidy_name(tag) for tag in string_list(tags or "[]")}
    return tuple(names.items()) or _WITHOUT


def _in_order(groups: Groups, picked: Collection[str]) -> Groups:
    """Order the groups by name, with the works without one at the end. When some are
    picked by their keys, only those."""
    keys = [key for key in groups if not picked or key in picked]
    keys.sort(key=lambda key: (key == _NONE_KEY, _name_order(groups[key].name or "")))
    return {key: groups[key] for key in keys}


def _name_order(name: str) -> tuple[object, ...]:
    """Order names without regard to accents, as a reader looks for them."""
    return natural_key(searchable(name)), name


def _by_collection(
    connection: sqlite3.Connection,
    matching: Condition,
    filters: ActiveFilters,
    saved_searches: SavedSearchStore,
) -> Groups:
    """Group by the stored collections, the saved searches, and the Favorites."""
    stored = _gather(
        connection,
        matching,
        "collections",
        lambda names: tuple(
            (f"sidecar:{name}", name)
            for name in dict.fromkeys(string_list(names or "[]"))
        ),
    )
    searches = {
        f"saved-search:{search['name']}": _group_of(
            search["name"],
            matching_orders(
                connection,
                all_of(
                    [
                        matching,
                        filter_condition(
                            connection, saved_filters(search), saved_searches
                        ),
                    ]
                ),
            ),
        )
        for search in saved_searches.list_from(connection)
    }
    groups = {key: one for key, one in (stored | searches).items() if one.orders}
    named = dict(
        sorted(
            groups.items(), key=lambda item: (_name_order(item[1].name or ""), item[0])
        )
    )
    picked = {
        f"{one['source']}:{one['name']}"
        for one in parse_collection_filters(
            filters.collections, frozenset({"sidecar", "saved-search"})
        )
    }
    if picked:
        return {key: group for key, group in named.items() if key in picked}
    liked = _group_of(
        None,
        matching_orders(connection, all_of([matching, Condition("favorite = 1")])),
    )
    favorites = {_FAVORITES_KEY: liked} if liked.orders else {}
    if filters.favorite:
        return favorites
    hung = set(chain.from_iterable(one.orders for one in (*groups.values(), liked)))
    others = [one for one in matching_orders(connection, matching) if one not in hung]
    rest = {_NONE_KEY: _group_of(None, others)} if others else {}
    return favorites | named | rest


def _group_of(name: str | None, orders: list[int]) -> Group:
    group = Group()
    group.orders.extend(orders)
    group.spellings[name] = 1
    return group


def _by_picked_folder(places: Mapping[int, str], folders: Iterable[str]) -> Groups:
    """Group by the picked folders. One inside another keeps its own works."""
    deepest = sorted(set(folders), key=len, reverse=True)
    orders: defaultdict[str, list[int]] = defaultdict(list)
    for order, path in places.items():
        inside = next(one for one in deepest if path.startswith(f"{one}/"))
        orders[inside].append(order)
    return {
        folder: _group_of(folder, orders[folder])
        for folder in sorted(orders, key=folder_key)
    }

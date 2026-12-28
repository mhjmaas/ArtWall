"""Which works belong together when the wall is grouped by more than its folders."""

from __future__ import annotations

import sqlite3
from array import array
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import chain
from typing import Literal

from artwall.artworks.name_filters import filtered_keys
from artwall.artworks.periods import PERIODS
from artwall.artworks.search_text import name_key, searchable
from artwall.artworks.starter_lists import ListName
from artwall.artworks.wall_order import folder_key, natural_key
from artwall.catalog.active_filters import (
    ActiveFilters,
    filter_condition,
    saved_filters,
)
from artwall.catalog.collection_filters import parse_collection_filters
from artwall.catalog.conditions import Condition, all_of
from artwall.catalog.files.chosen import first_places
from artwall.catalog.lists.on_works import all_names, entries_of_matches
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


@dataclass
class Group:
    """The works of one section, in the order of the wall."""

    # None when only its key tells what it is, for which the browser has words.
    name: str | None
    orders: array[int]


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


def _by_value(
    connection: sqlite3.Connection, matching: Condition, column: str
) -> dict[str | int | None, array[int]]:
    """Put every match with those that have the same value in a column."""
    found: defaultdict[str | int | None, array[int]] = defaultdict(lambda: array("i"))
    for order, value in connection.execute(
        f"SELECT catalog_order, {column} FROM artworks WHERE {matching.sql}"
        " ORDER BY catalog_order",
        matching.values,
    ):
        found[value].append(order)
    return found


def _by_details(
    connection: sqlite3.Connection,
    matching: Condition,
    filters: ActiveFilters,
    grouping: Grouping,
) -> Groups:
    """Group by what is stored with each work, and by the picked names alone when
    the filters pick some."""
    if grouping == "year":
        periods = _by_value(connection, matching, "period")
        return {one: Group(None, periods[one]) for one in PERIODS if one in periods}
    if grouping == "tag":
        groups = {
            name_key(group.name or ""): group
            for group in _by_entries(connection, matching, "tag")
        }
        return _in_order(groups, [key for key in map(name_key, filters.tags) if key])
    if grouping == "artist":
        groups = _by_artist(connection, matching)
        return _in_order(groups, filtered_keys("artist", filters.artists))
    names = all_names(connection, "style")
    groups = {
        name_key(name or ""): Group(name, orders)
        for style, orders in _by_value(connection, matching, "style_id").items()
        for name in [names.get(int(style)) if style else None]
    }
    return _in_order(groups, filtered_keys("style", filters.styles))


def _by_artist(connection: sqlite3.Connection, matching: Condition) -> Groups:
    """Group by artist, each by the most common spelling."""
    spellings: defaultdict[str, Counter[str]] = defaultdict(Counter)
    orders: defaultdict[str, list[int]] = defaultdict(list)
    for artist, found in _by_value(connection, matching, "artist").items():
        name = str(artist or "")
        spellings[name_key(name)][tidy_name(name)] += len(found)
        orders[name_key(name)].extend(found)
    return {
        key: Group(
            spellings[key].most_common(1)[0][0] or None, array("i", sorted(found))
        )
        for key, found in orders.items()
    }


def _by_entries(
    connection: sqlite3.Connection, matching: Condition, list_name: ListName
) -> list[Group]:
    """Group by the tags or the collections, with the works without any as the last."""
    names = all_names(connection, list_name)
    orders: defaultdict[int, array[int]] = defaultdict(lambda: array("i"))
    others = array("i")
    for order, entry_ids in entries_of_matches(connection, matching):
        # They have those of the other list too.
        own = [one for one in entry_ids if one in names]
        for entry_id in own:
            orders[entry_id].append(order)
        if not own:
            others.append(order)
    groups = [Group(names[entry_id], found) for entry_id, found in orders.items()]
    return [*groups, Group(None, others)] if others else groups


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
    stored = {
        f"sidecar:{group.name}": group
        for group in _by_entries(connection, matching, "collection")
        if group.name is not None
    }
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
    picked = parse_collection_filters(
        filters.collections, frozenset({"sidecar", "saved-search"})
    )
    if picked:
        # Collections can be picked in any spelling, and saved searches cannot.
        searched = {one["name"] for one in picked if one["source"] == "saved-search"}
        names = {name_key(one["name"]) for one in picked if one["source"] == "sidecar"}
        return {
            key: group
            for key, group in named.items()
            if (
                name_key(group.name or "") in names
                if key in stored
                else group.name in searched
            )
        }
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
    return Group(name, array("i", orders))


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

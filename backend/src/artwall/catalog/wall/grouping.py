"""Which works belong together when the wall is grouped by more than its folders."""

from __future__ import annotations

import sqlite3
from array import array
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import chain
from typing import Any, Literal

from artwall.artworks.name_filters import filtered_keys
from artwall.artworks.periods import PERIODS
from artwall.artworks.search_text import name_key, searchable
from artwall.artworks.starter_lists import ListName
from artwall.artworks.wall_order import folder_key, natural_key
from artwall.catalog.files.chosen import first_places
from artwall.catalog.filters.active import (
    ActiveFilters,
    filter_condition,
    saved_filters,
)
from artwall.catalog.filters.collections import parse_collection_filters
from artwall.catalog.filters.conditions import Condition, all_of
from artwall.catalog.lists.ids import find_ids, keys_of_entries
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

    # Of the section.
    key: str
    # None when only its key tells what it is, for which the browser has words.
    name: str | None
    orders: array[int]
    # Of its style, tag, or collection.
    entry_id: int | None = None


def group_works(
    connection: sqlite3.Connection,
    filters: ActiveFilters,
    grouping: Grouping,
    folders: Sequence[str],
    saved_searches: SavedSearchStore,
) -> list[Group]:
    """Put every match in its groups, each in the order of the wall.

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
        for group in groups:
            group.orders = array("i", sorted(group.orders, key=rank.__getitem__))
    return groups


def matching_orders(connection: sqlite3.Connection, matching: Condition) -> list[int]:
    rows = connection.execute(
        f"SELECT catalog_order FROM artworks WHERE {matching.sql}", matching.values
    )
    return sorted(order for (order,) in rows)


def _by_value(
    connection: sqlite3.Connection, matching: Condition, column: str
) -> dict[Any, array[int]]:
    """Put every match with those that have the same value in a column."""
    found: defaultdict[Any, array[int]] = defaultdict(lambda: array("i"))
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
) -> list[Group]:
    """Group by what is stored with each work, and by the picked names alone when
    the filters pick some."""
    if grouping == "year":
        periods = _by_value(connection, matching, "period")
        return [Group(one, None, periods[one]) for one in PERIODS if one in periods]
    if grouping == "artist":
        artists = filtered_keys("artist", filters.artists)
        groups = _by_artist(connection, matching)
        return _in_order([one for one in groups if not artists or one.key in artists])
    if grouping == "tag":
        picked = [key for key in map(name_key, filters.tags) if key]
        groups = _by_entries(connection, matching, "tag")
        return _in_order(_with_entry(connection, groups, "tag", picked))
    styles = filtered_keys("style", filters.styles)
    groups = _by_style(connection, matching)
    return _in_order(_with_entry(connection, groups, "style", styles))


def _with_entry(
    connection: sqlite3.Connection,
    groups: list[Group],
    list_name: ListName,
    picked: Sequence[str],
) -> list[Group]:
    """Return the groups of the entries that were picked by their names, or all without
    any. An empty name picks the works without an entry."""
    if not picked:
        return groups
    ids: set[int | None] = {*find_ids(connection, list_name, filter(None, picked))}
    if "" in picked:
        ids.add(None)
    return [group for group in groups if group.entry_id in ids]


def _by_artist(connection: sqlite3.Connection, matching: Condition) -> list[Group]:
    """Group by artist, each by the most common spelling."""
    spellings: defaultdict[str, Counter[str]] = defaultdict(Counter)
    orders: defaultdict[str, list[int]] = defaultdict(list)
    for artist, found in _by_value(connection, matching, "artist").items():
        name = artist or ""
        spellings[name_key(name)][tidy_name(name)] += len(found)
        orders[name_key(name)].extend(found)
    return [
        Group(
            key, spellings[key].most_common(1)[0][0] or None, array("i", sorted(found))
        )
        for key, found in orders.items()
    ]


def _by_style(connection: sqlite3.Connection, matching: Condition) -> list[Group]:
    names = all_names(connection, "style")
    keys = keys_of_entries(connection, "style", names)
    groups = []
    for style_id, orders in _by_value(connection, matching, "style_id").items():
        if style_id is None:
            groups.append(Group(_NONE_KEY, None, orders))
        else:
            groups.append(Group(keys[style_id], names[style_id], orders, style_id))
    return groups


def _by_entries(
    connection: sqlite3.Connection, matching: Condition, list_name: ListName
) -> list[Group]:
    """Group by the tags or the collections, with the works without any as the last."""
    names = all_names(connection, list_name)
    keys = keys_of_entries(connection, list_name, names)
    orders: defaultdict[int, array[int]] = defaultdict(lambda: array("i"))
    others = array("i")
    for order, entry_ids in entries_of_matches(connection, matching):
        # They have those of the other list too.
        own = [one for one in entry_ids if one in names]
        for entry_id in own:
            orders[entry_id].append(order)
        if not own:
            others.append(order)
    groups = [
        Group(keys[entry_id], names[entry_id], found, entry_id)
        for entry_id, found in orders.items()
    ]
    return [*groups, Group(_NONE_KEY, None, others)] if others else groups


def _in_order(groups: Iterable[Group]) -> list[Group]:
    """Order the groups by name, with the works without one at the end."""
    return sorted(
        groups,
        key=lambda group: (
            group.name is None,
            _name_order(group.name or ""),
            # Of two entries that show the same name, the older one.
            group.entry_id or 0,
        ),
    )


def _name_order(name: str) -> tuple[object, ...]:
    """Order names without regard to accents, as a reader looks for them."""
    return natural_key(searchable(name)), name


def _by_collection(
    connection: sqlite3.Connection,
    matching: Condition,
    filters: ActiveFilters,
    saved_searches: SavedSearchStore,
) -> list[Group]:
    """Group by the stored collections, the saved searches, and the Favorites."""
    picked = parse_collection_filters(
        filters.collections, frozenset({"sidecar", "saved-search"})
    )
    names = [one["name"] for one in picked if one["source"] == "sidecar"]
    searched = {one["name"] for one in picked if one["source"] == "saved-search"}
    stored = [
        replace(group, key=_key_of_collection(group))
        for group in _by_entries(connection, matching, "collection")
        if group.entry_id is not None
    ]
    searches = []
    for one in saved_searches.stored(connection):
        found = filter_condition(connection, saved_filters(one), saved_searches)
        orders = matching_orders(connection, all_of([matching, found]))
        if orders:
            name = one.search["name"]
            searches.append(_group_of(f"saved-search:{name}", name, orders))
    if picked:
        # Collections can be picked in any spelling, and saved searches cannot.
        ids = set(find_ids(connection, "collection", names))
        stored = [group for group in stored if group.entry_id in ids]
        searches = [group for group in searches if group.name in searched]
    named = sorted(
        [*stored, *searches],
        key=lambda group: (_name_order(group.name or ""), group.key),
    )
    if picked:
        return named
    matches = matching_orders(connection, all_of([matching, Condition("favorite = 1")]))
    liked = _group_of(_FAVORITES_KEY, None, matches)
    favorites = [liked] if matches else []
    if filters.favorite:
        return favorites
    hung = set(chain.from_iterable(one.orders for one in (*named, liked)))
    others = [one for one in matching_orders(connection, matching) if one not in hung]
    rest = [_group_of(_NONE_KEY, None, others)] if others else []
    return [*favorites, *named, *rest]


def _key_of_collection(group: Group) -> str:
    """Return the key of a stored collection, which has its name as it is spelled, and
    what tells it from another one that shows the same name."""
    name = group.name or ""
    return f"sidecar:{name}{group.key.removeprefix(name_key(name))}"


def _group_of(key: str, name: str | None, orders: list[int]) -> Group:
    return Group(key, name, array("i", orders))


def _by_picked_folder(places: Mapping[int, str], folders: Iterable[str]) -> list[Group]:
    """Group by the picked folders. One inside another keeps its own works."""
    deepest = sorted(set(folders), key=len, reverse=True)
    orders: defaultdict[str, list[int]] = defaultdict(list)
    for order, path in places.items():
        inside = next(one for one in deepest if path.startswith(f"{one}/"))
        orders[inside].append(order)
    return [
        _group_of(folder, folder, orders[folder])
        for folder in sorted(orders, key=folder_key)
    ]

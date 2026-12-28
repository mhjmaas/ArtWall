"""The search and the filters that choose an Active result set."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass

from artwall.artworks.name_filters import filtered_keys
from artwall.artworks.periods import present_periods
from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.artworks.search_text import name_key, search_terms
from artwall.catalog.filters.collections import parse_collection_filters
from artwall.catalog.filters.conditions import (
    Condition,
    all_of,
    any_of,
    has_entry,
    has_status,
    has_title_words,
    has_words,
    is_inside,
    is_one_of,
)
from artwall.catalog.lists.ids import find_ids
from artwall.catalog.lists.in_searches import EntriesToFilter
from artwall.catalog.saved_searches import SavedSearchStore, StoredSearch


@dataclass(frozen=True)
class ActiveFilters:
    """Values of one kind are alternatives, and the kinds narrow each other."""

    query: str = ""
    folders: Sequence[str] = ()
    collections: Sequence[str] = ()
    artists: Sequence[str] = ()
    years: Sequence[str] = ()
    tags: Sequence[str] = ()
    styles: Sequence[str] = ()
    kinds: Sequence[ArtworkKind] = ()
    statuses: Sequence[StatusFilter] = ()
    favorite: bool | None = None
    title: str = ""
    # The very entries that a saved search has, in place of the names of styles, tags,
    # and stored collections, which can mean another entry.
    entries: EntriesToFilter | None = None


NO_FILTERS = ActiveFilters()


def saved_filters(stored: StoredSearch) -> ActiveFilters:
    """Return the filters that a saved search stands for."""
    search = stored.search
    return ActiveFilters(
        query=search["query"],
        folders=search["folders"],
        collections=search["collections"],
        artists=search["artists"],
        years=search["years"],
        tags=search["tags"],
        styles=search["styles"],
        kinds=search["kinds"],
        statuses=search["statuses"],
        entries=stored.entries,
    )


def _entries_by_name(
    connection: sqlite3.Connection, filters: ActiveFilters, collections: Sequence[str]
) -> EntriesToFilter:
    """Return the entries that the names in the filters mean, in any language."""
    styles = filtered_keys("style", filters.styles)
    tags = [tag for tag in filters.tags if name_key(tag)]
    without: list[int | None] = [None] if "" in styles else []
    return EntriesToFilter(
        styles=[*without, *find_ids(connection, "style", filter(None, styles))]
        if styles
        else None,
        tags=find_ids(connection, "tag", tags) if tags else None,
        collections=find_ids(connection, "collection", collections)
        if collections
        else None,
    )


def filter_condition(
    connection: sqlite3.Connection,
    filters: ActiveFilters,
    saved_searches: SavedSearchStore,
) -> Condition:
    """Build the SQL condition, with the saved searches as they are now."""
    chosen = parse_collection_filters(
        filters.collections, frozenset({"sidecar", "saved-search"})
    )
    stored = [one["name"] for one in chosen if one["source"] == "sidecar"]
    searches = [one["name"] for one in chosen if one["source"] == "saved-search"]
    entries = filters.entries or _entries_by_name(connection, filters, stored)
    alternatives = []
    if entries.collections:
        alternatives.append(has_entry(entries.collections))
    if searches:
        alternatives += [
            # These hold no other saved searches, so this goes no deeper.
            filter_condition(connection, saved_filters(search), saved_searches)
            for search in saved_searches.named(connection, searches)
        ]

    artists = filtered_keys("artist", filters.artists)
    periods = [period for period in present_periods(filters.years) if period]
    folders = [folder for folder in filters.folders if folder]
    # The quickest come first, because SQLite stops at one that does not match.
    conditions = []
    if filters.favorite is not None:
        conditions.append(Condition("favorite = ?", (filters.favorite,)))
    if artists:
        conditions.append(is_one_of("artist_key", artists))
    if periods:
        conditions.append(is_one_of("period", periods))
    if entries.styles is not None:
        conditions.append(_has_style(entries.styles))
    if filters.kinds:
        conditions.append(is_one_of("kind", filters.kinds))
    if filters.statuses:
        conditions.append(has_status(filters.statuses))
    if entries.tags is not None:
        conditions.append(has_entry(entries.tags))
    if folders:
        conditions.append(is_inside(folders))
    conditions.append(has_title_words(search_terms(filters.title)))
    conditions.append(has_words(search_terms(filters.query)))
    if chosen:
        conditions.append(any_of(alternatives))
    return all_of(conditions)


def _has_style(entry_ids: Sequence[int | None]) -> Condition:
    """Match artworks with one of the styles, or without one for None."""
    styles = [one for one in entry_ids if one is not None]
    alternatives = [is_one_of("style_id", styles)]
    if len(styles) < len(entry_ids):
        alternatives.append(Condition("style_id IS NULL"))
    return any_of(alternatives)

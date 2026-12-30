"""The search and the filters that choose an Active result set."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from artwall.artworks.name_filters import NameField, filtered_keys
from artwall.artworks.periods import present_periods
from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.artworks.search_text import name_key, search_terms
from artwall.catalog.filters.collections import parse_collection_filters
from artwall.catalog.filters.conditions import (
    Condition,
    all_of,
    any_of,
    has_entry,
    has_entry_in,
    has_search_term,
    has_status,
    has_title_words,
    is_inside,
    is_one_of,
)
from artwall.catalog.lists.artists.entries import artists_with_word, entries_with_word
from artwall.catalog.lists.fuzzy_entries import read_fuzzy_entries, read_fuzzy_title_words
from artwall.catalog.lists.in_filters import ids_in_filter
from artwall.catalog.lists.in_searches import EntriesToFilter
from artwall.catalog.saved_searches import SavedSearchStore, StoredSearch
from artwall.catalog.translating.untranslated import untranslated_works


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
    # The works that could not be translated into this language.
    untranslated: str | None = None
    # The very entries that a saved search has, in place of the names of artists, styles,
    # tags, and stored collections, which can mean another entry.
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


def entries_by_name(
    connection: sqlite3.Connection, field: NameField, values: Iterable[str]
) -> list[int | None] | None:
    """Return the artists or the styles that the values of a filter mean, in any
    language, with None for the works without one. It is None when they filter
    nothing."""
    keys = filtered_keys(field, values)
    if not keys:
        return None
    found = ids_in_filter(connection, field, filter(None, keys))
    return [None, *found] if "" in keys else [*found]


def _entries_by_name(
    connection: sqlite3.Connection,
    filters: ActiveFilters,
    collections: Sequence[str],
    more_artists: Mapping[str, int],
) -> EntriesToFilter:
    """Return the entries that the names in the filters mean."""
    artists = entries_by_name(connection, "artist", filters.artists)
    if artists is not None:
        keys = filtered_keys("artist", filters.artists)
        artists += [more_artists[key] for key in keys if key in more_artists]
    tags = [tag for tag in filters.tags if name_key(tag)]
    return EntriesToFilter(
        artists=artists,
        styles=entries_by_name(connection, "style", filters.styles),
        tags=ids_in_filter(connection, "tag", tags) if tags else None,
        collections=ids_in_filter(connection, "collection", collections)
        if collections
        else None,
    )


def filter_condition(
    connection: sqlite3.Connection,
    filters: ActiveFilters,
    saved_searches: SavedSearchStore,
    more_artists: Mapping[str, int] | None = None,
) -> Condition:
    """Build the SQL condition, with the saved searches as they are now.

    More_artists are artists to filter by too, also some who are no entries, by the keys of
    their names, with the IDs that they have in the works that are looked through."""
    chosen = parse_collection_filters(
        filters.collections, frozenset({"sidecar", "saved-search"})
    )
    stored = [one["name"] for one in chosen if one["source"] == "sidecar"]
    searches = [one["name"] for one in chosen if one["source"] == "saved-search"]
    entries = filters.entries or _entries_by_name(
        connection, filters, stored, more_artists or {}
    )
    alternatives = []
    if entries.collections:
        alternatives.append(has_entry(entries.collections))
    if searches:
        alternatives += [
            # These hold no other saved searches, so this goes no deeper.
            filter_condition(connection, saved_filters(search), saved_searches)
            for search in saved_searches.named(connection, searches)
        ]

    periods = [period for period in present_periods(filters.years) if period]
    folders = [folder for folder in filters.folders if folder]
    # The quickest come first, because SQLite stops at one that does not match.
    conditions = []
    if filters.favorite is not None:
        conditions.append(Condition("favorite = ?", (filters.favorite,)))
    if filters.untranslated is not None:
        failed = untranslated_works(connection, filters.untranslated)
        conditions.append(
            Condition(
                "number IN (SELECT value FROM json_each(?))", (json.dumps(failed),)
            )
        )
    if entries.artists is not None:
        conditions.append(has_entry_in("artist_id", entries.artists))
    if periods:
        conditions.append(is_one_of("period", periods))
    if entries.styles is not None:
        conditions.append(has_entry_in("style_id", entries.styles))
    if filters.kinds:
        conditions.append(is_one_of("kind", filters.kinds))
    if filters.statuses:
        conditions.append(has_status(filters.statuses))
    if entries.tags is not None:
        conditions.append(has_entry(entries.tags))
    if folders:
        conditions.append(is_inside(folders))
    in_title = search_terms(filters.title)
    # A single word has to be in the title.
    conditions.append(
        has_title_words(
            {
                term: artists_with_word(connection, term) if len(in_title) > 1 else []
                for term in in_title
            }
        )
    )
    # Fuzzy matching: a misspelled word still finds the entries whose names have
    # a word spelled like it, and the words of titles that are spelled like it.
    # Both indexes are built once per call, for all terms. A term also finds the
    # entries whose names have it as a part, as it did before the fuzzy index.
    fuzzy_entries = read_fuzzy_entries(connection)
    fuzzy_title_words = read_fuzzy_title_words(connection)
    conditions += [
        has_search_term(
            term,
            sorted(
                fuzzy_entries.matching(term)
                | set(entries_with_word(connection, term))
            ),
            sorted(fuzzy_title_words.alike(term)),
        )
        for term in search_terms(filters.query)
    ]
    if chosen:
        conditions.append(any_of(alternatives))
    return all_of(conditions)

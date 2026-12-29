"""Everything that can filter the catalog, with how much of it each option holds."""

from __future__ import annotations

import sqlite3
import threading
from collections import Counter
from dataclasses import dataclass

from artwall.artworks.name_filters import SAVED_SEARCH
from artwall.artworks.name_order import name_order
from artwall.artworks.periods import PERIODS
from artwall.catalog.files.folders import count_folders
from artwall.catalog.filters.active import filter_condition, saved_filters
from artwall.catalog.filters.collection_options import (
    CollectionOption,
    OptionSummary,
    stored_collections,
    with_cover,
)
from artwall.catalog.filters.name_options import (
    EntryChoice,
    EntryOption,
    NameOption,
    NamesBeside,
    artist_or_style_options,
    count_curation,
    entry_choices,
    entry_options,
    read_entry_names,
)
from artwall.catalog.lists.counts import count_works
from artwall.catalog.lists.entries import LIST_NAMES, entry_names
from artwall.catalog.lists.ids import names_of_entries
from artwall.catalog.lists.other_languages import (
    by_name,
    names_beside,
    names_that_show_otherwise,
    other_languages,
)
from artwall.catalog.queries import MatchSummary, summarize_matches
from artwall.catalog.saved_searches import SavedSearchStore, StoredSearch
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.snapshot_cache import SnapshotCache


@dataclass(frozen=True)
class FolderOption:
    """A folder with the number of artworks in it and in its descendants."""

    folder: str
    count: int


@dataclass(frozen=True)
class FilterOptions:
    """Every filter option, counted over one whole catalog snapshot."""

    snapshot: int
    favorites: OptionSummary
    folders: list[FolderOption]
    collections: list[CollectionOption]
    artists: list[EntryOption]
    years: list[NameOption]
    tags: list[EntryOption]
    styles: list[EntryOption]
    # Every style, tag, and collection of the lists, to choose from in the edit
    # form, also those without works: the styles by name, the others most used first.
    style_choices: list[EntryChoice]
    tag_choices: list[EntryChoice]
    collection_choices: list[EntryChoice]
    # Every kind and every filter for the status, also those without works. A work whose
    # match is not confirmed counts for its status as well.
    kinds: list[NameOption]
    statuses: list[NameOption]
    # By list, the names that mean an entry without showing, such as those in other
    # languages, each with the one that shows.
    other_names: dict[str, dict[str, str]]
    # The languages of the styles, tags, and collections without a name in the one of
    # Artwall.
    names_in_other_languages: dict[str, str]


@dataclass(frozen=True)
class _StoredOptions:
    """The options that only change with the catalog snapshot."""

    folders: list[FolderOption]
    collections: list[CollectionOption]
    artists: list[EntryOption]
    years: list[NameOption]
    tags: list[EntryOption]
    styles: list[EntryOption]
    style_choices: list[EntryChoice]
    tag_choices: list[EntryChoice]
    collection_choices: list[EntryChoice]
    kinds: list[NameOption]
    statuses: list[NameOption]
    other_names: dict[str, dict[str, str]]
    names_in_other_languages: dict[str, str]


class FilterOptionsReader:
    """Read filter options, deriving what a snapshot determines only once."""

    def __init__(self, saved_searches: SavedSearchStore) -> None:
        self._saved_searches = saved_searches
        self._stored = SnapshotCache(_stored_options)
        # What each predicate finds in the snapshot. Asking again takes a pass over
        # the catalog, and saved searches change between snapshots.
        self._found: SnapshotCache[dict[str, OptionSummary]] = SnapshotCache(
            lambda _: {}
        )
        # One reader at a time, so that nobody counts the same search beside another.
        self._reading = threading.Lock()

    def read(self, connection: sqlite3.Connection) -> FilterOptions:
        """Return the options of the snapshot that the connection is reading."""
        with self._reading:
            stored = self._stored.read(connection)
            searches = [
                self._saved_search(connection, search)
                for search in self._saved_searches.stored(connection)
            ]
            return FilterOptions(
                snapshot=snapshot_version(connection),
                favorites=_favorites(connection),
                folders=stored.folders,
                collections=sorted(
                    [*searches, *stored.collections],
                    key=lambda one: name_order(one.name),
                ),
                artists=stored.artists,
                years=stored.years,
                tags=stored.tags,
                styles=stored.styles,
                style_choices=stored.style_choices,
                tag_choices=stored.tag_choices,
                collection_choices=stored.collection_choices,
                kinds=stored.kinds,
                statuses=stored.statuses,
                other_names=stored.other_names,
                names_in_other_languages=stored.names_in_other_languages,
            )

    def _saved_search(
        self, connection: sqlite3.Connection, stored: StoredSearch
    ) -> CollectionOption:
        filters = saved_filters(stored)
        found = self._found.read(connection)
        key = repr(filters)
        summary = found.get(key)
        if summary is None:
            matching = filter_condition(connection, filters, self._saved_searches)
            summary = with_cover(connection, summarize_matches(connection, matching))
            found[key] = summary
        return CollectionOption(
            source="saved-search",
            name=stored.search["name"],
            value=SAVED_SEARCH + stored.search["name"],
            count=summary.count,
            cover=summary.cover,
        )


def _favorites(connection: sqlite3.Connection) -> OptionSummary:
    """Count the favorites through their index, because they change at any time."""
    count, first_order = connection.execute(
        "SELECT COUNT(*), MIN(catalog_order) FROM artworks WHERE favorite = 1"
    ).fetchone()
    return with_cover(connection, MatchSummary(count, first_order))


def _stored_options(connection: sqlite3.Connection) -> _StoredOptions:
    """Count what is stored with the artworks."""
    periods = dict(
        connection.execute(
            "SELECT period, COUNT(*) FROM artworks GROUP BY period"
        ).fetchall()
    )
    curation = count_curation(connection)
    works = count_works(connection)
    languages = other_languages(connection)
    beside = names_beside(connection)
    return _StoredOptions(
        folders=[FolderOption(*one) for one in count_folders(connection)],
        collections=stored_collections(connection, works, beside),
        artists=artist_or_style_options(connection, "artist", beside),
        years=[
            NameOption(period, periods[period])
            for period in PERIODS
            if period in periods
        ],
        tags=entry_options(read_entry_names(connection, "tag", beside), works),
        styles=artist_or_style_options(connection, "style", beside),
        style_choices=entry_choices(entry_names(connection, "style"), beside),
        tag_choices=_most_used_first(entry_names(connection, "tag"), works, beside),
        collection_choices=_most_used_first(
            entry_names(connection, "collection"), works, beside
        ),
        kinds=curation.kinds,
        statuses=curation.statuses,
        other_names={
            f"{one}s": names_that_show_otherwise(connection, one) for one in LIST_NAMES
        },
        names_in_other_languages=by_name(
            languages, names_of_entries(connection, languages)
        ),
    )


def _most_used_first(
    names: dict[int, str], works: Counter[int], beside: NamesBeside
) -> list[EntryChoice]:
    """Order the entries of a list by how many artworks have them."""
    order = sorted(names, key=lambda one: -works[one])
    return entry_choices({one: names[one] for one in order}, beside)

"""Everything that can filter the catalog, with how much of it each option holds."""

from __future__ import annotations

import sqlite3
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass

from artwall.artworks.periods import PERIODS
from artwall.catalog.files.folders import count_folders
from artwall.catalog.filters.active import filter_condition, saved_filters
from artwall.catalog.filters.name_options import (
    NameOption,
    count_curation,
    entry_options,
)
from artwall.catalog.lists.counts import count_works
from artwall.catalog.lists.entries import LIST_NAMES, entry_names
from artwall.catalog.lists.ids import names_of_entries
from artwall.catalog.lists.on_works import all_names, entries_of_matches
from artwall.catalog.lists.other_languages import (
    by_name,
    names_that_show_otherwise,
    other_languages,
)
from artwall.catalog.queries import MatchSummary, summarize_matches
from artwall.catalog.saved_searches import SavedSearchStore, StoredSearch
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.snapshot_cache import SnapshotCache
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
class FolderOption:
    """A folder with the number of artworks in it and in its descendants."""

    folder: str
    count: int


@dataclass(frozen=True)
class CollectionOption(OptionSummary):
    """A source-qualified collection."""

    source: str
    name: str


@dataclass(frozen=True)
class FilterOptions:
    """Every filter option, counted over one whole catalog snapshot."""

    snapshot: int
    favorites: OptionSummary
    folders: list[FolderOption]
    collections: list[CollectionOption]
    artists: list[NameOption]
    years: list[NameOption]
    tags: list[NameOption]
    styles: list[NameOption]
    # Every style, tag, and collection of the lists, to choose from in the edit
    # form, also those without works: the styles by name, the others most used first.
    style_choices: list[str]
    tag_choices: list[str]
    collection_choices: list[str]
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
    artists: list[NameOption]
    years: list[NameOption]
    tags: list[NameOption]
    styles: list[NameOption]
    style_choices: list[str]
    tag_choices: list[str]
    collection_choices: list[str]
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
                collections=[*searches, *stored.collections],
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
            summary = _with_cover(connection, summarize_matches(connection, matching))
            found[key] = summary
        return CollectionOption(
            source="saved-search",
            name=stored.search["name"],
            count=summary.count,
            cover=summary.cover,
        )


def _with_cover(connection: sqlite3.Connection, matches: MatchSummary) -> OptionSummary:
    row = connection.execute(
        "SELECT id, sha256 FROM artworks WHERE catalog_order = ?",
        (matches.first_order,),
    ).fetchone()
    return OptionSummary(
        count=matches.count,
        cover=None if row is None else Cover(row["id"], row["sha256"]),
    )


def _favorites(connection: sqlite3.Connection) -> OptionSummary:
    """Count the favorites through their index, because they change at any time."""
    count, first_order = connection.execute(
        "SELECT COUNT(*), MIN(catalog_order) FROM artworks WHERE favorite = 1"
    ).fetchone()
    return _with_cover(connection, MatchSummary(count, first_order))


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
    return _StoredOptions(
        folders=[FolderOption(*one) for one in count_folders(connection)],
        collections=_sidecar_collections(connection, works),
        artists=entry_options(connection, "artist_id"),
        years=[
            NameOption(period, periods[period])
            for period in PERIODS
            if period in periods
        ],
        tags=[
            NameOption(name, works[entry_id])
            for entry_id, name in all_names(connection, "tag").items()
            if works[entry_id]
        ],
        styles=entry_options(connection, "style_id"),
        style_choices=list(entry_names(connection, "style").values()),
        tag_choices=_most_used_first(entry_names(connection, "tag"), works),
        collection_choices=_most_used_first(
            entry_names(connection, "collection"), works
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


def _most_used_first(names: dict[int, str], works: Counter[int]) -> list[str]:
    """Order the names of a list by how many artworks have them."""
    return [names[one] for one in sorted(names, key=lambda one: -works[one])]


def _sidecar_collections(
    connection: sqlite3.Connection, works: Counter[int]
) -> list[CollectionOption]:
    """Return the collections that artworks have, by name."""
    covers = _distinct_covers(_possible_covers(connection))
    options = []
    names = all_names(connection, "collection")
    for entry_id, name in sorted(
        names.items(), key=lambda one: (one[1].casefold(), one[1], one[0])
    ):
        if entry_id not in covers:
            continue
        summary = _with_cover(
            connection, MatchSummary(works[entry_id], covers[entry_id])
        )
        options.append(
            CollectionOption(
                source="sidecar", name=name, count=summary.count, cover=summary.cover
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

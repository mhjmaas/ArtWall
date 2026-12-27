"""Everything that can filter the catalog, with how much of it each option holds."""

from __future__ import annotations

import sqlite3
import threading
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from artwall.artworks.periods import PERIODS
from artwall.artworks.search_text import name_key
from artwall.catalog.active_filters import filter_condition, saved_filters
from artwall.catalog.codec import string_list
from artwall.catalog.files.folders import count_folders
from artwall.catalog.lists.entries import entry_names
from artwall.catalog.name_options import (
    NameOption,
    count_curation,
    style_options,
    without_name,
)
from artwall.catalog.queries import MatchSummary, summarize_matches
from artwall.catalog.saved_searches import SavedSearch, SavedSearchStore
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.core.text import tidy_name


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
                for search in self._saved_searches.list_from(connection)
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
            )

    def _saved_search(
        self, connection: sqlite3.Connection, search: SavedSearch
    ) -> CollectionOption:
        filters = saved_filters(search)
        found = self._found.read(connection)
        key = repr(filters)
        summary = found.get(key)
        if summary is None:
            matching = filter_condition(connection, filters, self._saved_searches)
            summary = _with_cover(connection, summarize_matches(connection, matching))
            found[key] = summary
        return CollectionOption(
            source="saved-search",
            name=search["name"],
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


class _NameTally:
    """Count names that only differ in letter case and spaces as one."""

    def __init__(self) -> None:
        self._spellings: defaultdict[str, Counter[str]] = defaultdict(Counter)

    def add(self, names: Iterable[str]) -> None:
        """Count the names of one artwork, each of them once."""
        for key, spelling in {
            name_key(name): tidy_name(name) for name in names
        }.items():
            self._spellings[key][spelling] += 1

    def options(self) -> list[NameOption]:
        """Return every name by its most common spelling, in order of the names."""
        return [NameOption(name, count) for name, count in self.counts()]

    def counts(self) -> list[tuple[str, int]]:
        """Return the same names, each with how many artworks have it."""
        return [
            (spellings.most_common(1)[0][0], spellings.total())
            for _, spellings in sorted(self._spellings.items())
        ]


def _stored_options(connection: sqlite3.Connection) -> _StoredOptions:
    """Count what is stored with the artworks, mostly in a single pass over them."""
    artists = _NameTally()
    without_artist = 0
    tags = _NameTally()
    periods: Counter[str] = Counter()
    # Artworks share their sets of collections, so each set is parsed once. The first
    # artwork of every set can be a cover.
    set_counts: Counter[str] = Counter()
    set_starts: dict[str, int] = {}
    for order, artist, period, artwork_tags, collections in connection.execute(
        "SELECT catalog_order, artist, period, tags, collections"
        " FROM artworks ORDER BY catalog_order"
    ):
        if artist:
            artists.add([artist])
        else:
            without_artist += 1
        tags.add(string_list(artwork_tags))
        periods[period] += 1
        set_counts[collections] += 1
        set_starts.setdefault(collections, order)
    curation = count_curation(connection)
    collections = _sidecar_collections(connection, set_counts, set_starts)
    return _StoredOptions(
        folders=[FolderOption(*one) for one in count_folders(connection)],
        collections=collections,
        artists=[*artists.options(), *without_name(without_artist)],
        years=[
            NameOption(period, periods[period]) for period in PERIODS if periods[period]
        ],
        tags=tags.options(),
        styles=style_options(connection, curation.unstyled),
        style_choices=entry_names(connection, "style"),
        tag_choices=_most_used_first(entry_names(connection, "tag"), tags.counts()),
        collection_choices=_most_used_first(
            entry_names(connection, "collection"),
            [(one.name, one.count) for one in collections],
        ),
        kinds=curation.kinds,
        statuses=curation.statuses,
    )


def _most_used_first(names: list[str], used: Iterable[tuple[str, int]]) -> list[str]:
    """Order the names of a list by how many artworks have them."""
    counts: Counter[str] = Counter()
    for name, count in used:
        counts[name_key(name)] += count
    return sorted(names, key=lambda name: -counts[name_key(name)])


def _sidecar_collections(
    connection: sqlite3.Connection,
    set_counts: Counter[str],
    set_starts: dict[str, int],
) -> list[CollectionOption]:
    """Return the collections that are stored with the artworks, by name."""
    counts: Counter[str] = Counter()
    candidates: defaultdict[str, list[int]] = defaultdict(list)
    for collections, first_order in set_starts.items():
        for name in set(string_list(collections)):
            counts[name] += set_counts[collections]
            candidates[name].append(first_order)

    covers = _distinct_covers(candidates)
    options = []
    for name in sorted(counts, key=lambda name: (name.casefold(), name)):
        summary = _with_cover(connection, MatchSummary(counts[name], covers[name]))
        options.append(
            CollectionOption(
                source="sidecar", name=name, count=summary.count, cover=summary.cover
            )
        )
    return options


def _distinct_covers(candidates: dict[str, list[int]]) -> dict[str, int]:
    """Give each collection its first artwork that is not another one's cover.

    Those with the least to choose from go first, and fall back on their very first.
    """
    covers: dict[str, int] = {}
    used: set[int] = set()
    for name in sorted(candidates, key=lambda name: (len(candidates[name]), name)):
        orders = candidates[name]
        covers[name] = next((one for one in orders if one not in used), orders[0])
        used.add(covers[name])
    return covers

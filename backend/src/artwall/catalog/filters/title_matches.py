"""The works that have the words of a search in a title: first those of which the title on
the screen has them, and then those that have them in another language."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from artwall.artworks.matching_names import lacking_words, language_with_words
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import search_terms
from artwall.catalog.filters.active import ActiveFilters, filter_condition
from artwall.catalog.filters.conditions import Condition
from artwall.catalog.filters.spellings import Spellings, is_known
from artwall.catalog.lists.artists.entries import artists_with_word
from artwall.catalog.queries import count_after, select_places
from artwall.catalog.records import wall_records
from artwall.catalog.saved_searches import SavedSearchStore
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import snapshot_version
from artwall.catalog.texts.language import shown_language
from artwall.catalog.texts.works import read_titles
from artwall.core.database import connect_database
from artwall.languages.showing import language_to_show

# Of how many works the titles are read first. Nearly always, enough of them have the words
# on the screen. Otherwise each next time takes twice as many.
_AT_FIRST = 25


@dataclass(frozen=True)
class MatchedTitle:
    """The title of a work that has the words, when the one on the screen lacks some."""

    title: str
    language: str


@dataclass(frozen=True)
class TitleMatches:
    """The first works with the words in a title, and how many there are."""

    found: list[tuple[ArtworkRecord, MatchedTitle | None]]
    total: int
    snapshot: int
    misspelled: list[str]
    """The words that nothing has, so that others that are spelled like them count."""


@dataclass(frozen=True)
class _Match:
    """A match by its place in the catalog order."""

    order: int
    matched: MatchedTitle | None


class TitleSearch:
    """Finds works by their titles, for the matches in the filter drawer."""

    def __init__(self, data_dir: Path, saved_searches: SavedSearchStore) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"
        self._saved_searches = saved_searches

    def find(self, limit: int, filters: ActiveFilters) -> TitleMatches:
        """Return the first works that match the filters, with the words of their title
        filter. Without words, none do."""
        initialize_database(self.data_dir, self.db_path)
        with connect_database(self.data_dir, self.db_path) as connection:
            connection.execute("BEGIN")
            snapshot = snapshot_version(connection)
            words = search_terms(filters.title)
            if not words:
                return TitleMatches([], 0, snapshot, [])
            spellings = self._saved_searches.spellings_of(connection, words)
            matching = filter_condition(connection, filters, self._saved_searches)
            found, total = _first_matches(
                connection, matching, list(spellings.values()), limit
            )
            rows = select_places(connection, [one.order for one in found])
            records = wall_records(connection, rows)
            titles = [one.matched for one in found]
            return TitleMatches(
                list(zip(records, titles, strict=True)),
                total,
                snapshot,
                [word for word in words if not is_known(connection, word)],
            )


def _first_matches(
    connection: sqlite3.Connection,
    matching: Condition,
    words: list[Spellings],
    limit: int,
) -> tuple[list[_Match], int]:
    """Return the first matches, those with the words on the screen before the others,
    and the number of all."""
    chosen = shown_language(connection)

    # Only worked out for words that a title on the screen lacks, which few do.
    @cache
    def those_called(word: Spellings) -> frozenset[int]:
        return frozenset(artists_with_word(connection, word))

    def without_artists(
        lacking: list[Spellings], artist_id: int | None
    ) -> list[Spellings]:
        """Leave out the words that the artist has, but not when that are all of the
        search, because those only find a title that has them."""
        if not lacking or all(artist_id in those_called(word) for word in words):
            return lacking
        return [word for word in lacking if artist_id not in those_called(word)]

    on_screen: list[_Match] = []
    others: list[_Match] = []
    at_once = _AT_FIRST
    last, seen, is_last = -1, 0, False
    while not is_last:
        some = connection.execute(
            "SELECT catalog_order, number, artist_id FROM artworks"
            f" WHERE catalog_order > ? AND {matching.sql}"
            " ORDER BY catalog_order LIMIT ?",
            (last, *matching.values, at_once),
        ).fetchall()
        is_last = len(some) < at_once
        at_once *= 2
        titles = read_titles(connection, [work["number"] for work in some])
        for order, number, artist_id in some:
            last, seen = order, seen + 1
            shown = language_to_show(titles[number], chosen)
            lacking = lacking_words(titles[number].get(shown or "", ""), words)
            lacking = without_artists(lacking, artist_id)
            matched = _matched_title(titles[number], shown, lacking)
            if matched is not None:
                others.append(_Match(order, matched))
                continue
            on_screen.append(_Match(order, None))
            if len(on_screen) == limit:
                return on_screen, seen + count_after(connection, matching, last)
    return [*on_screen, *others][:limit], seen


def _matched_title(
    titles: Mapping[str, str], shown: str | None, lacking: list[Spellings]
) -> MatchedTitle | None:
    """Return the title that has the words that the shown one lacks, if it lacks any."""
    if shown is None or not lacking:
        return None
    language = language_with_words(titles, shown, lacking)
    return None if language is None else MatchedTitle(titles[language], language)

"""What did not work of the translations into a language, and still counts: works and
names that failed, and names of works that a source did not tell because it did not
answer. In SQL that runs in the caller's transaction.

The number on the Curator's page, the filter of the wall, and asking for them once more
all go by this. It looks at what the works are now, so one that somebody translated,
hid from the Curator, or deleted since is in none of them."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.snapshot_cache import SnapshotCache
from artwall.catalog.translating.failed import failed_names, failed_works
from artwall.catalog.translating.lacking import Among, works_lacking
from artwall.catalog.translating.named import LackingName, ListedKey
from artwall.catalog.translating.names import all_names_lacking, texts_lacking
from artwall.catalog.translating.names_of import entries_on_works
from artwall.catalog.translating.proposed import proposed_lacking


@dataclass(frozen=True)
class Unanswered:
    """The works that lack a name because a source did not answer."""

    source: str
    works: int
    titles: int
    """How many of them lack a title. The others only lack the name of the artist."""


@dataclass(frozen=True)
class Untranslated:
    """What did not work in one language."""

    language: str
    works: tuple[int, ...] = ()
    """The numbers of those that failed."""
    names: int = 0
    """The artists, styles, tags, collections, and suggestions for those."""
    unanswered: tuple[Unanswered, ...] = field(default=())

    @property
    def is_nothing(self) -> bool:
        return not (self.works or self.names or self.unanswered)


def untranslated_works(connection: sqlite3.Connection, language: str) -> list[int]:
    """Return the numbers of the works that could not be translated into a language.

    One that only lacks a name which failed by itself is not among them: that is told of
    the name."""
    noted = failed_works(connection, language)
    if not noted:
        return []
    told = {
        key.entry_id
        for key in failed_names(connection, language)
        if isinstance(key, ListedKey)
    }
    on_works = entries_on_works(connection, noted)
    entries = [
        one.key.entry_id
        for one in all_names_lacking(connection, language, on_works)
        if isinstance(one.key, ListedKey)
        and one.kind != "artist"
        and one.key.entry_id not in told
    ]
    return [
        one.work
        for one in works_lacking(
            connection, language, Among(noted, entries), without_artists=told
        )
    ]


def untranslated_names(
    connection: sqlite3.Connection, language: str, hidden: SnapshotCache[HiddenNames]
) -> list[LackingName]:
    """Return the names that could not be translated, as far as the Curator may hear of
    them."""
    noted = failed_names(connection, language)
    if not noted:
        return []
    entries = [one.entry_id for one in noted if isinstance(one, ListedKey)]
    found = texts_lacking(connection, language, entries)
    if len(entries) < len(noted):
        proposed = proposed_lacking(connection, language, hidden.read(connection))
        found += [one for one in proposed if one.key in noted]
    return found


def unanswered_works(
    connection: sqlite3.Connection, language: str
) -> dict[str, dict[int, bool]]:
    """Return the works that lack a title or the name of their artist because a source
    did not answer, by the name of that, each with whether it lacks the title."""
    sources = dict(
        connection.execute(
            "SELECT work, source FROM names_unanswered WHERE language = ?", (language,)
        ).fetchall()
    )
    if not sources:
        return {}
    found: defaultdict[str, dict[int, bool]] = defaultdict(dict)
    for one in works_lacking(connection, language, Among([*sources])):
        if one.title or one.artist:
            found[sources[one.work]][one.work] = one.title
    return dict(sorted(found.items()))


def read_untranslated(
    connection: sqlite3.Connection, hidden: SnapshotCache[HiddenNames]
) -> tuple[Untranslated, ...]:
    """Return what did not work in each language, without those where all did."""
    languages = connection.execute(
        "SELECT language FROM untranslated_works UNION"
        " SELECT language FROM untranslated_names UNION"
        " SELECT language FROM names_unanswered ORDER BY language"
    ).fetchall()
    found = (_of_language(connection, one, hidden) for (one,) in languages)
    return tuple(one for one in found if not one.is_nothing)


def _of_language(
    connection: sqlite3.Connection, language: str, hidden: SnapshotCache[HiddenNames]
) -> Untranslated:
    return Untranslated(
        language,
        tuple(untranslated_works(connection, language)),
        len(untranslated_names(connection, language, hidden)),
        tuple(
            Unanswered(source, len(works), sum(works.values()))
            for source, works in unanswered_works(connection, language).items()
        ),
    )

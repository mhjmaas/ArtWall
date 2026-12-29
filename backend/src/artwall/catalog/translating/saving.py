"""Saving what sources call works and their artists, in the caller's transaction.

It adds names and nothing else: a work keeps its match, its status, and every text that
it has, but for those that only the Curator made."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from artwall.artworks.artists.one_artist import is_users
from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import Origin, is_a_source
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Texts
from artwall.artworks.work_texts import texts_of
from artwall.catalog.lists.artists.one_artist import settle_artist
from artwall.catalog.lists.texts import read_texts
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.saving.settled import Settled, with_settled_titles
from artwall.catalog.translating.asked import note_artist_asked, note_asked
from artwall.catalog.translating.gained import entries_gained, works_gained
from artwall.catalog.translating.lacking import CAN_BE_TRANSLATED
from artwall.catalog.translating.unanswered import note_answered
from artwall.core.busy_database import can_pass
from artwall.languages.offered import NOT_KNOWN, OFFERED


@dataclass(frozen=True)
class FoundNames:
    """What a source tells about a work of an order by the page of its match."""

    work: int
    """Its number."""
    link: str
    """The page that was asked for."""
    also_read: tuple[str, ...] = ()
    """Pages that were read on the way, such as the item in Wikidata of a work of a
    museum. They become a match of the work with their first title."""
    titles: Callable[[ArtworkRecord], Settled] = lambda _: Settled()
    """Tells which titles a work gets, as it is when they are saved."""
    artist: Callable[[ArtworkRecord], ToldArtist | None] = lambda _: None
    """Tells likewise what is known about its artist."""
    is_all: bool = True
    """Whether the source told all that was asked. Otherwise, such as without the names
    of the artist, it is asked again."""


@dataclass(frozen=True)
class FoundArtist:
    """What came of asking for the artist of a work by name."""

    work: int
    name: str
    """What was asked for."""
    language: str
    told: ToldArtist | None = None


def match_origins(record: ArtworkRecord) -> dict[str, Origin]:
    """Return who gave a work the title and the artist that it has now, by the page of
    each match."""
    titles = texts_of(record, "title").values()
    given = [one.origin for one in titles if one.text and not one.outdated]
    if artist := record.origins.fields.get("artist"):
        given.append(artist)
    return {one.link: one for one in given if is_a_source(one) and one.link}


@dataclass
class SavedNames:
    """What came of saving the names of works."""

    changed: bool = False
    failed: dict[int, Exception] = field(default_factory=dict)
    """The works that could not be saved, by their numbers, with why."""


def save_found_names(
    connection: sqlite3.Connection, found: Sequence[FoundNames]
) -> SavedNames:
    """Save what sources tell about works. One that cannot be saved stays as it is, and
    costs the others nothing, but a catalog that is busy or whose disk fails ends all of
    it.

    What a work is now decides: one that is no art any more stays as it is, and so does
    one that got another match, which is asked for in its turn."""
    saved = SavedNames()
    for one in found:
        connection.execute("SAVEPOINT one_work")
        try:
            saved.changed |= _save_names(connection, one)
        # Nobody knows yet what can go wrong with a work, and whoever asks logs it.
        except Exception as error:
            if can_pass(error):
                raise
            connection.execute("ROLLBACK TO one_work")
            saved.failed[one.work] = error
        connection.execute("RELEASE one_work")
    return saved


def _save_names(connection: sqlite3.Connection, found: FoundNames) -> bool:
    row = _row_of(connection, found.work)
    if row is None:
        return False
    before = detailed_record(connection, row)
    if found.link not in match_origins(before):
        return False
    record = with_settled_titles(before, found.titles(before))
    changed = record != before
    if changed:
        update_record(connection, record)
        for language in _changed_in(
            texts_of(before, "title"), texts_of(record, "title")
        ):
            works_gained(connection, [found.work], language)
    if told := found.artist(before):
        changed |= _keep_artist(connection, row, record, told)
    if found.is_all:
        pages = (found.link, *found.also_read)
        note_asked(connection, found.work, pages, OFFERED)
        note_answered(connection, found.work)
    return changed


def save_found_artist(connection: sqlite3.Connection, found: FoundArtist) -> bool:
    """Save what Wikidata tells about an artist who was asked for by name, by one of
    their works, and return whether anything changed."""
    row = _row_of(connection, found.work)
    if row is None or row["artist_id"] is None:
        return False
    # In every language when it answered with all that it has.
    languages = OFFERED if found.told else (found.language,)
    note_artist_asked(connection, row["artist_id"], found.name, languages)
    if found.told is None:
        return False
    record = detailed_record(connection, row)
    return _keep_artist(connection, row, record, found.told)


def _row_of(connection: sqlite3.Connection, work: int) -> sqlite3.Row | None:
    row: sqlite3.Row | None = connection.execute(
        f"SELECT * FROM artworks WHERE number = ? AND {CAN_BE_TRANSLATED}", (work,)
    ).fetchone()
    return row


def _keep_artist(
    connection: sqlite3.Connection,
    row: sqlite3.Row,
    record: ArtworkRecord,
    told: ToldArtist,
) -> bool:
    artist_id = row["artist_id"]
    if artist_id is None or record.artist is None:
        return False
    before = read_texts(connection, [artist_id])[artist_id]
    if is_users(before.names.get(NOT_KNOWN)):
        # From before Artwall kept languages. It goes on to show in each of them.
        return False
    settle_artist(connection, record.id, record.artist, told)
    after = read_texts(connection, [artist_id]).get(artist_id)
    if after is not None:
        for language in _changed_in(before.names, after.names):
            entries_gained(connection, [artist_id], language)
    return after != before


def _changed_in(before: Texts, after: Texts) -> set[str]:
    """Return the languages in which a source gave another text."""
    return {one for one in OFFERED if after.get(one) != before.get(one)}

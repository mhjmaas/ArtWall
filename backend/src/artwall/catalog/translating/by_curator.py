"""The works that the Curator translates, in the catalog's database: asking for one,
what it lacks, and keeping what came of it."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import get_args

from artwall.artworks.record import ArtworkRecord, WorkPart
from artwall.artworks.texts import Texts, is_missing
from artwall.artworks.work_texts import texts_of
from artwall.catalog.for_curator.known_art import read_known
from artwall.catalog.lists.texts import read_texts
from artwall.catalog.queries import find_row, read_artwork
from artwall.catalog.schema import open_catalog
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.texts.language import has_switched
from artwall.catalog.texts.works import hold_back
from artwall.catalog.translating import orders, queue
from artwall.catalog.translating.again import (
    NOTHING,
    PartsOfEntries,
    is_ordered_again,
    note_entries_made,
    note_work_made,
    parts_of_entries,
    parts_of_work,
)
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.failed import forget_failed_works
from artwall.catalog.translating.gained import entries_gained, works_gained
from artwall.catalog.translating.lacking import ToAsk, all_to_ask
from artwall.catalog.translating.names.keeping import keep_given_names
from artwall.catalog.translating.names.lacking import (
    entries_known,
    entries_of_work,
    names_lacking,
    of_entries,
)
from artwall.catalog.translating.names.named import GivenName, LackingName
from artwall.catalog.translating.names.queue import given_up
from artwall.catalog.translating.queue import Translating
from artwall.catalog.translating.translated import (
    SavedTranslation,
    Translated,
    keep_translated,
)
from artwall.catalog.translating.unanswered import (
    note_unanswered,
    tell_unanswered_again,
)
from artwall.languages.offered import ENGLISH

CAN_BE_ASKED_FOR = ("curated", "checked-by-you", "unable-to-match", "waiting")
"""What the Curator or a user looked at. One of those that waits is curated first."""


class NotTranslatedError(ValueError):
    """Only art that was curated is translated."""


class CuratorsTranslations:
    """Reads and keeps the translations of single works."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.db_path = data_dir / "catalog.sqlite3"

    def ask_for(self, artwork_id: str, language: str, can_ask: CanAsk) -> bool | None:
        """Have the Curator translate a work, first in line, and return whether it waits
        for that now: it does not when nothing is missing. None when it is unknown.
        Raises NotTranslatedError. Open pages follow it with the new snapshot."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            row = find_row(connection, artwork_id)
            if row is None:
                return None
            if row["kind"] != "art" or row["curation_status"] not in CAN_BE_ASKED_FOR:
                raise NotTranslatedError(artwork_id)
            record = read_artwork(connection, row["id"])
            if record is None or not _lacks(
                connection, row["number"], record, language
            ):
                return False
            orders.order_work(connection, row["number"], language, can_ask)
            advance_snapshot(connection)
            return True

    def state_of(self, record: ArtworkRecord) -> dict[str, bool]:
        """Tell whether a work lacks anything in the language in which it shows, whether
        that is offered to be translated, and whether it waits for that. What waits to
        be curated gets the language by that.

        Somebody who only ever used English is offered nothing, although a work can have
        a text in another language alone."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            row = find_row(connection, record.id)
            if (
                row is None
                or row["kind"] != "art"
                or row["curation_status"] not in CAN_BE_ASKED_FOR
            ):
                return {"is_missing": False, "is_offered": False, "waits": False}
            work, language = row["number"], record.shown_in
            is_missing = row["curation_status"] != "waiting" and _lacks(
                connection, work, record, language
            )
            uses_others = language != ENGLISH or has_switched(connection)
            return {
                "is_missing": is_missing,
                "is_offered": is_missing and uses_others,
                # What is only made again is there meanwhile.
                "waits": queue.waits(connection, work, language)
                and (is_missing or not is_ordered_again(connection, work, language)),
            }

    def left_after_curating(self, artwork_id: str, language: str) -> Translating | None:
        """Return a work that was just curated and still lacks a text, or None when it
        is gone, is no art any more, or waits for its translation already."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            row = find_row(connection, artwork_id)
            if row is None or row["kind"] != "art":
                return None
            if queue.waits(connection, row["number"], language):
                return None
            return Translating(row["number"], language, row["id"])

    def to_make_again(self, one: Translating) -> frozenset[str]:
        """Return the parts of a work that an order still has to make again."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            return parts_of_work(connection, one.work, one.language)

    def names_lacking(self, one: Translating) -> list[LackingName]:
        """Return the names that the entries of a work lack, without that of an artist
        whom the Curator may not know, or for whom a source did not answer."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            record = read_artwork(connection, one.artwork_id)
            if record is None:
                return []
            entries = entries_of_work(connection, one.work)
            again = parts_of_entries(connection, one.language, entries)
            lacking = _names_lacking(
                connection, one.work, record, one.language, again=again
            )
            if queue.goes_with_its_order(connection, one):
                # Asked for with the names of the order, as often as that may be.
                without = given_up(connection, one.language)
                lacking = [name for name in lacking if name.key not in without]
            if _was_silent(connection, one):
                lacking = [name for name in lacking if name.kind != "artist"]
            return lacking

    def hides_entries(self, entry_ids: Collection[int]) -> bool:
        """Tell whether the Curator may not hear of any of these entries any more."""
        if not entry_ids:
            return False
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            return not entries_known(connection, entry_ids).issuperset(entry_ids)

    def names_of_entries(self, artwork_id: str) -> list[Texts]:
        """Return the names in every language of the style, tags, and collections of a
        work."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            row = find_row(connection, artwork_id)
            if row is None:
                return []
            others = [
                one
                for one in entries_of_work(connection, row["number"])
                if one != row["artist_id"]
            ]
            return [texts.names for texts in read_texts(connection, others).values()]

    def keep_names(self, one: Translating, given: Sequence[GivenName]) -> bool:
        """Keep what the Curator calls entries, and return whether anything changed."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            kept = keep_given_names(connection, one.language, of_entries(given))
            note_entries_made(connection, one.language, kept.made)
            entries_gained(connection, kept.made, one.language)
            return kept.changed

    def keep(
        self, one: Translating, translated: Translated, hidden: Collection[WorkPart]
    ) -> SavedTranslation:
        """Save the translations of a work without a new snapshot, and that the Curator
        may not hear of some of its texts."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            saved = keep_translated(connection, one.work, one.language, translated)
            if saved.changed or saved.made:
                works_gained(connection, [one.work], one.language)
            note_work_made(connection, one.work, one.language, saved.made)
            if saved.is_there:
                for part in hidden:
                    hold_back(connection, one.work, part)
            return saved

    def still_to_ask(self, one: Translating, can_ask: CanAsk) -> list[ToAsk]:
        """Return what no source answered yet about the names of a work."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            return all_to_ask(connection, one.language, can_ask, [one.work])

    def note_silent(self, one: Translating, source: str | None) -> None:
        """Keep that a source did not answer about a work, or that all did."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            if source is not None:
                note_unanswered(connection, [one.work], one.language, source)
                return
            connection.execute(
                "DELETE FROM names_unanswered WHERE work = ? AND language = ?",
                (one.work, one.language),
            )

    def release(self, one: Translating, *, put_off: bool = False) -> None:
        """Let a busy work wait again, without counting a try. Put off, it goes after
        the others of its order."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            queue.release(connection, one, put_off=put_off)

    def failed(self, one: Translating) -> bool:
        """Count a failed try of a busy work, and return whether it left the queue."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            return queue.note_failed_try(connection, one)

    def waits(self, one: Translating) -> bool:
        """Tell whether a work waits for its translation still."""
        with open_catalog(self.data_dir, self.db_path, "BEGIN") as connection:
            return queue.waits(connection, one.work, one.language)

    def done(self, one: Translating) -> None:
        """Take a work out of the queue that needs nothing more."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            forget_failed_works(connection, one.language, [one.work])
            queue.leave(connection, one.language, [one.work])

    def leave_without_model(self) -> int:
        """Take out the works that wait for the Curator but belong to no order, and
        return how many."""
        with open_catalog(self.data_dir, self.db_path) as connection:
            count = queue.leave_without_model(connection)
            tell_unanswered_again(connection)
            return count


def _lacks(
    connection: sqlite3.Connection, work: int, record: ArtworkRecord, language: str
) -> bool:
    parts: tuple[WorkPart, ...] = get_args(WorkPart)
    return any(is_missing(texts_of(record, part), language) for part in parts) or bool(
        _names_lacking(connection, work, record, language)
    )


def _names_lacking(
    connection: sqlite3.Connection,
    work: int,
    record: ArtworkRecord,
    language: str,
    *,
    again: PartsOfEntries = NOTHING,
) -> list[LackingName]:
    entries = entries_of_work(connection, work)
    lacking = names_lacking(connection, language, entries, again=again)
    if any(one.kind == "artist" for one in lacking):
        [known] = read_known(connection, [record.id]) or [record]
        if known.artist != record.artist:
            # Only the name of a file that is hidden tells who it is.
            lacking = [one for one in lacking if one.kind != "artist"]
    return lacking


def _was_silent(connection: sqlite3.Connection, one: Translating) -> bool:
    row = connection.execute(
        "SELECT 1 FROM names_unanswered WHERE work = ? AND language = ?"
        " AND NOT asked_again",
        (one.work, one.language),
    ).fetchone()
    return row is not None

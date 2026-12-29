"""Publishing a scan: every step from its files to the new catalog snapshot."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Sequence

from artwall.artworks.file_titles import with_languages_of_sidecars
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.wall_order import wall_key
from artwall.catalog.file_names import NamesToRead
from artwall.catalog.files.sidecars import follow_sidecars
from artwall.catalog.files.table import StoredFile, store_files
from artwall.catalog.folder_marks import (
    apply_folder_marks,
    follow_moved_folders,
    keep_places_that_count,
)
from artwall.catalog.lists.artists.entries import forget_unused_artists
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.from_files import (
    NamesFromFiles,
    add_names_in_use,
    without_removed,
)
from artwall.catalog.lists.ids import forget_unlisted
from artwall.catalog.lists.on_works import copy_names, store_names
from artwall.catalog.lists.proposing.suggestions import copy_suggestions, follow_new_ids
from artwall.catalog.matcher import Matches, match_files
from artwall.catalog.missing import follow_missing, forget_places_left
from artwall.catalog.queue.entries import copy_entries, follow_scan
from artwall.catalog.snapshot import (
    NoArtFoundError,
    note_commit,
    publish_staged_records,
    remember_former_ids,
    stage_records,
)
from artwall.catalog.texts.works import copy_texts, store_texts
from artwall.catalog.translating.asked import copy_asked
from artwall.catalog.wall.order import hang_in_order


def publish_scan(
    connection: sqlite3.Connection,
    scanned: Sequence[ArtworkRecord],
    may_lose_all: Callable[[], bool],
) -> None:
    """Make the files of a scan the catalog, in the caller's transaction.

    Raises NoArtFoundError for no files at all when there was art, unless that may all
    go missing."""
    if (
        not scanned
        and connection.execute("SELECT 1 FROM artworks").fetchone()
        and not may_lose_all()
    ):
        raise NoArtFoundError
    records = sorted(scanned, key=lambda record: wall_key(record.relative_path))
    matches = match_files(connection, records)
    names = NamesToRead(connection, records)
    without_removed_names = without_removed(connection)

    # Identical files are one artwork, with what the first of them tells.
    first: dict[str, ArtworkRecord] = {}
    for record in records:
        first.setdefault(record.id, record)

    def completed(new: ArtworkRecord) -> ArtworkRecord:
        # First, because a title that a sidecar tells is more than the name of a file.
        new = with_languages_of_sidecars(new, new.sidecars)
        return without_removed_names(names.fill_in(new))

    staged = stage_records(connection, first.values(), matches, completed)
    follow_missing(connection, matches)
    publish_staged_records(connection)
    copy_names(connection, staged.copied)
    copy_texts(connection, staged.copied)
    copy_asked(connection, staged.copied)
    ids = EntryIds(connection, find=NamesFromFiles(connection).find)
    store_names(connection, staged.new, ids)
    store_texts(connection, staged.new)
    follow_sidecars(connection, first.values())
    store_files(connection, [*_present(records), *matches.missing])
    hang_in_order(connection)
    note_commit(connection)
    names.follow_scan()
    follow_moved_folders(connection, matches)
    follow_places(connection, matches)
    add_names_in_use(connection)
    forget_unlisted(connection)
    forget_unused_artists(connection)
    _follow_ids(connection, [record.id for record in staged.new.values()], matches)


def follow_places(connection: sqlite3.Connection, matches: Matches) -> None:
    """Keep the places that files left while their marks still count, forget the others,
    and give the works their kinds."""
    keep_places_that_count(connection, matches)
    forget_places_left(connection, matches.returned_elsewhere)
    apply_folder_marks(connection)


def _present(records: Sequence[ArtworkRecord]) -> list[StoredFile]:
    return [
        StoredFile(
            artwork_id=record.id,
            relative_path=record.relative_path,
            sha256=record.sha256,
            file_size=record.file_size,
            modified_at=record.modified_at,
            missing=False,
            mark=None,
        )
        for record in records
    ]


def _follow_ids(
    connection: sqlite3.Connection,
    new: Sequence[str],
    matches: Matches,
) -> None:
    """Let the queue, the suggestions, and links follow the artworks that changed."""
    copy_entries(connection, matches.copied)
    copy_suggestions(connection, matches.copied)
    follow_scan(connection, new, matches.goes_on, matches.copied, matches.returned)
    remember_former_ids(connection, matches.goes_on)
    follow_new_ids(connection)

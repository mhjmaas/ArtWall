"""Works that a picture to add is the very same file of, and bringing a missing one back
without a scan.

It is afterwards as a scan that finds the file at that place would leave it, apart from
what the user chose.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from artwall.artworks.record import ArtworkKind, ArtworkRecord, make_artwork_id
from artwall.catalog.files.folders import with_folders_around
from artwall.catalog.files.hanging import hang, take_off
from artwall.catalog.files.moves import strongest
from artwall.catalog.files.publishing import follow_places
from artwall.catalog.files.table import add_files, read_places
from artwall.catalog.folder_marks import follow_moved_folders, read_marks, set_mark
from artwall.catalog.lists.artists.entries import forget_unused_artists
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.on_works import number_of
from artwall.catalog.matcher import Matches, match_returned
from artwall.catalog.missing import follow_missing
from artwall.catalog.records import as_in
from artwall.catalog.snapshot import load_details, merge_record


@dataclass(frozen=True)
class KnownWork:
    """The work with the content of a file, and where its own files are or were."""

    work: ArtworkRecord
    is_missing: bool
    """It has no file left that can be opened, whether or not a scan noticed that."""

    marks: Mapping[str, ArtworkKind]
    """Of every folder that has one."""

    def marked_folder(self, folder: str) -> str | None:
        """Return the folder that has the mark which counts in a folder: itself, or the
        nearest one around it."""
        around = with_folders_around(folder)
        return next((one for one in around if one in self.marks), None)

    @property
    def earlier_kind(self) -> ArtworkKind | None:
        """The kind that its earlier folders still give it in a folder without a mark:
        AI image or Other. What was art there has to be asked."""
        mark = strongest(place.mark for place in self.work.places)
        return None if mark == "art" else mark


def find_known(
    connection: sqlite3.Connection,
    art_root: Path,
    sha256: str,
    language: str | None = None,
) -> KnownWork | None:
    """Return the work that has this content now, as it shows in the chosen language or
    in another one. One that went on with other content is not the same."""
    artwork_id = make_artwork_id(sha256)
    work = load_details(connection, artwork_id)
    if work is None:
        return None
    places = read_places(connection, [artwork_id])[artwork_id]
    is_there = any(
        not place.missing and _can_be_opened(art_root / place.relative_path)
        for place in places
    )
    return KnownWork(
        replace(as_in(connection, work, language), places=places),
        is_missing=not is_there,
        marks=read_marks(connection),
    )


def _can_be_opened(path: Path) -> bool:
    try:
        with path.open("rb"):
            return True
    except OSError:
        return False


def bring_back(
    connection: sqlite3.Connection,
    found: ArtworkRecord,
    change: Callable[[ArtworkRecord], ArtworkRecord],
) -> ArtworkRecord:
    """Hang a missing work again with the file that was found for it, and return it
    with what the user changed."""
    matches = match_returned(connection, found)
    stored = load_details(connection, found.id)
    if stored is None:
        raise LookupError(found.id)
    names_read = matches.follow_names(stored.names_read)
    work = change(merge_record(replace(stored, names_read=names_read), found))
    number = number_of(connection, work.id)
    known = (number, EntryIds.of_work(connection, number, work.shown_in))
    follow_missing(connection, matches)
    take_off(connection, work.id)
    # Those of a work that went on with other content while they were away.
    connection.execute(
        "DELETE FROM artwork_files WHERE missing = 1 AND sha256 = ?", (work.sha256,)
    )
    # The mark of its folder follows below, with those of its other places.
    hang(connection, work, None, known)
    if work.artist != stored.artist:
        forget_unused_artists(connection)
    add_files(
        connection, [file for file in matches.missing if file.artwork_id == work.id]
    )

    _follow_folders(connection, matches)
    follow_places(connection, matches)
    return work


def _follow_folders(connection: sqlite3.Connection, matches: Matches) -> None:
    """Let the marks of folders follow the file, but give no folder another one.

    A scan takes a folder of which all files are in another one now for a renamed one.
    Here the user chose that other one, and saw what it is marked as. So the earlier
    folder keeps its mark, which still counts for the picture."""
    before = read_marks(connection)
    follow_moved_folders(connection, matches)
    after = read_marks(connection)
    if after.keys() - before.keys():
        for folder in after.keys() | before.keys():
            set_mark(connection, folder, before.get(folder))

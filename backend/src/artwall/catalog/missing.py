"""Artwork without any file left, kept with everything that is stored about it until a
file returns or a user removes it, and copies of other artwork that are missing.

Missing artwork is in a table of its own, so that nothing that reads the artworks can
show it. Where files are missing from is in the table of all files.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from typing import NamedTuple

from artwall.catalog.codec import ARTWORK_COLUMNS
from artwall.catalog.files.folders import parent_of
from artwall.catalog.files.moves import Move, still_counts
from artwall.catalog.files.table import read_places
from artwall.catalog.folder_marks import mark_of, read_marks
from artwall.catalog.matcher import Matches

_COLUMNS = ", ".join(ARTWORK_COLUMNS)
_MISSING_COPIES = "missing = 1 AND artwork_id IN (SELECT id FROM artworks)"


class Missing(NamedTuple):
    """What the art root lacks of what the catalog knows."""

    # Those without any file left.
    works: int
    # Of the works that are there, the files that are gone.
    copies: int

    def __str__(self) -> str:
        """Name both numbers, or the one that is not 0."""
        parts = [
            f"{count:,} {one if count == 1 else many}"
            for count, one, many in (
                (self.works, "work", "works"),
                (self.copies, "copy", "copies"),
            )
            if count
        ]
        return " and ".join(parts) or "nothing"


class OtherWorksMissingError(ValueError):
    """Raised when something else is missing than a user was told."""

    def __init__(self, found: Missing) -> None:
        if not any(found):
            message = "Nothing is missing any more, so nothing was removed."
        else:
            verb = "is" if sum(found) == 1 else "are"
            message = f"{found} {verb} missing now, so nothing was removed."
        super().__init__(message)


def count_missing(connection: sqlite3.Connection) -> Missing:
    """Return how many works are missing, and how many copies of other works."""
    row = connection.execute(
        "SELECT (SELECT count(*) FROM missing_artworks),"
        f" (SELECT count(*) FROM artwork_files WHERE {_MISSING_COPIES})"
    ).fetchone()
    return Missing(*row)


def follow_missing(connection: sqlite3.Connection, matches: Matches) -> None:
    """Keep the works of which a scan found no file, and forget those that returned.

    It runs before the scan replaces the artworks. A work that waited for the Curator
    gets the status back that it had before.
    """
    connection.executemany(
        "DELETE FROM missing_artworks WHERE id = ?",
        [(one,) for one in matches.returned],
    )
    lost = [(one,) for one in matches.lost]
    connection.executemany(
        f"INSERT INTO missing_artworks ({_COLUMNS}) SELECT {_COLUMNS} FROM artworks"
        " WHERE id = ?",
        lost,
    )
    connection.executemany(
        "UPDATE missing_artworks SET curation_status = (SELECT earlier"
        " FROM curator_queue WHERE artwork_id = missing_artworks.id)"
        " WHERE id = ? AND id IN (SELECT artwork_id FROM curator_queue)",
        lost,
    )


def forget_places_left(
    connection: sqlite3.Connection, returned: Mapping[str, list[Move]]
) -> None:
    """Forget where works were missing from that returned to another place.

    But not a place whose mark still counts, because the new one can be another copy:
    an AI image must not become art while the drive that it is on is away.

    It runs once the marks followed their folders, and before the works get their kinds.
    """
    marks = read_marks(connection)
    for artwork_id, places in read_places(connection, returned.keys()).items():
        old_marks = {place.relative_path: place.mark for place in places}
        connection.executemany(
            "DELETE FROM artwork_files WHERE artwork_id = ? AND relative_path = ?",
            [
                (artwork_id, move.old)
                for move in returned[artwork_id]
                if not still_counts(
                    old_marks[move.old], mark_of(parent_of(move.new), marks)
                )
            ],
        )


def remove_missing(connection: sqlite3.Connection, told: Missing) -> None:
    """Forget all missing works and copies for good, with what only the works were
    known by.

    Raises OtherWorksMissingError unless there are as many of both as the user was
    told: more may have gone missing since, with a drive that was not connected any
    more.
    """
    found = count_missing(connection)
    if found != told:
        raise OtherWorksMissingError(found)
    for table in ("former_ids", "list_suggestion_works"):
        connection.execute(
            f"DELETE FROM {table} WHERE artwork_id IN (SELECT id FROM missing_artworks)"
        )
    connection.execute("DELETE FROM missing_artworks")
    connection.execute("DELETE FROM artwork_files WHERE missing = 1")

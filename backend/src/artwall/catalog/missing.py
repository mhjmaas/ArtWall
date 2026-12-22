"""Artwork whose file is gone, kept with everything that is stored about it until the
file returns or a user removes it.

It is in a table of its own, so that nothing that reads the artworks can show it.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

from artwall.artworks.record import path_in_id
from artwall.catalog.codec import ARTWORK_COLUMNS

_COLUMNS = ", ".join(ARTWORK_COLUMNS)


class OtherWorksMissingError(ValueError):
    """Raised when another number of works is missing than a user was told."""

    def __init__(self, count: int) -> None:
        if count == 0:
            message = "No works are missing any more, so nothing was removed."
        elif count == 1:
            message = "1 work is missing now, so nothing was removed."
        else:
            message = f"{count:,} works are missing now, so nothing was removed."
        super().__init__(message)


def count_missing(connection: sqlite3.Connection) -> int:
    """Return how many works are missing."""
    count: int = connection.execute("SELECT count(*) FROM missing_artworks").fetchone()[
        0
    ]
    return count


def follow_missing(
    connection: sqlite3.Connection, displaced: Mapping[str, str]
) -> None:
    """Keep the works that a scan did not find, and forget those that returned.

    It goes by the matches that CatalogMatcher left in its temporary table, before the
    scan replaces the artworks. A work that waited for the Curator gets the status back
    that it had before. Displaced works are missing from where an equal one was that
    has their path now, by both Artwork IDs, because an ID is only there once.
    """
    connection.execute(
        "DELETE FROM missing_artworks"
        " WHERE id IN (SELECT id FROM temp.matched_artwork_ids)"
    )
    connection.execute(
        f"INSERT INTO missing_artworks ({_COLUMNS}) SELECT {_COLUMNS} FROM artworks"
        " WHERE id NOT IN (SELECT id FROM temp.matched_artwork_ids)"
    )
    connection.execute(
        "UPDATE missing_artworks SET curation_status = (SELECT earlier"
        " FROM curator_queue WHERE artwork_id = missing_artworks.id)"
        " WHERE id IN (SELECT artwork_id FROM curator_queue)"
    )
    connection.executemany(
        "UPDATE missing_artworks SET id = ?, relative_path = ? WHERE id = ?",
        [(left, path_in_id(left), missing) for missing, left in displaced.items()],
    )


def remove_missing(connection: sqlite3.Connection, count: int) -> None:
    """Forget all missing works for good, with what only they were known by.

    Raises OtherWorksMissingError unless there are as many as the user was told: more
    may have gone missing since, with a drive that was not connected any more.
    """
    found = count_missing(connection)
    if found != count:
        raise OtherWorksMissingError(found)
    for table in ("former_ids", "list_suggestion_works"):
        connection.execute(
            f"DELETE FROM {table} WHERE artwork_id IN (SELECT id FROM missing_artworks)"
        )
    connection.execute("DELETE FROM missing_artworks")

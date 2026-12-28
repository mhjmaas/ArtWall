"""Remove one artwork and every reference to it from the catalog."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from artwall.artworks.record import ArtworkRecord, without_path
from artwall.catalog.files.hanging import take_off
from artwall.catalog.files.table import read_places
from artwall.catalog.folder_marks import apply_folder_marks
from artwall.catalog.queries import read_artworks
from artwall.catalog.queue.entries import tidy
from artwall.catalog.records import detailed_record
from artwall.catalog.schema import initialize_database
from artwall.catalog.snapshot import advance_snapshot
from artwall.core.database import connect_database


class CatalogRemover:
    """Delete one confirmed present or missing artwork in a transaction."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._db_path = data_dir / "catalog.sqlite3"

    def get_missing(self, artwork_id: str) -> ArtworkRecord | None:
        """Return one missing artwork with everything stored about it."""
        initialize_database(self._data_dir, self._db_path)
        with connect_database(self._data_dir, self._db_path) as connection:
            connection.execute("BEGIN")
            return _read_missing(connection, without_path(artwork_id))

    def places(self) -> set[str]:
        """Return every cataloged image path, including missing places."""
        initialize_database(self._data_dir, self._db_path)
        with connect_database(self._data_dir, self._db_path) as connection:
            rows = connection.execute(
                "SELECT relative_path FROM artwork_files"
                " UNION SELECT relative_path FROM artworks"
                " UNION SELECT relative_path FROM missing_artworks"
            )
            return {row[0] for row in rows}

    def was_committed(self, operation_id: str) -> bool:
        """Tell whether this operation's catalog transaction committed."""
        initialize_database(self._data_dir, self._db_path)
        with connect_database(self._data_dir, self._db_path) as connection:
            return (
                connection.execute(
                    "SELECT 1 FROM deletion_commits WHERE id = ?", (operation_id,)
                ).fetchone()
                is not None
            )

    def delete(
        self,
        artwork_id: str,
        *,
        sha256: str,
        places: Sequence[str],
        operation_id: str,
    ) -> ArtworkRecord | None:
        """Delete one confirmed artwork, or return None if it changed."""
        initialize_database(self._data_dir, self._db_path)
        with connect_database(self._data_dir, self._db_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            id_ = without_path(artwork_id)
            row = connection.execute(
                "SELECT * FROM artworks WHERE id = ?", (id_,)
            ).fetchone()
            missing = row is None
            if missing:
                row = connection.execute(
                    "SELECT * FROM missing_artworks WHERE id = ?", (id_,)
                ).fetchone()
            if row is None or row["sha256"] != sha256:
                return None
            stored_places = {
                one[0]
                for one in connection.execute(
                    "SELECT relative_path FROM artwork_files WHERE artwork_id = ?",
                    (row["id"],),
                )
            }
            if stored_places != set(places):
                return None
            connection.execute(
                "INSERT INTO deletion_commits (id, artwork_id, sha256)"
                " VALUES (?, ?, ?)",
                (operation_id, row["id"], sha256),
            )
            if missing:
                record = _read_missing(connection, row["id"])
                remove_missing_work(connection, row["id"])
            else:
                record = _read_present(connection, row["id"])
                remove_work(connection, row["id"])
            apply_folder_marks(connection)
            tidy(connection)
            advance_snapshot(connection)
            connection.execute(
                "UPDATE catalog_commit SET count = (SELECT count(*) FROM artworks)"
            )
            return record


def remove_work(connection: sqlite3.Connection, artwork_id: str) -> None:
    """Remove a present artwork and all of its places and references."""
    take_off(connection, artwork_id)
    _remove_references(connection, artwork_id)


def remove_missing_work(connection: sqlite3.Connection, artwork_id: str) -> None:
    """Remove a missing artwork and all of its places and references."""
    connection.execute(
        "DELETE FROM artwork_entries"
        " WHERE work = (SELECT number FROM missing_artworks WHERE id = ?)",
        (artwork_id,),
    )
    connection.execute("DELETE FROM missing_artworks WHERE id = ?", (artwork_id,))
    connection.execute("DELETE FROM artwork_files WHERE artwork_id = ?", (artwork_id,))
    _remove_references(connection, artwork_id)


def _remove_references(connection: sqlite3.Connection, artwork_id: str) -> None:
    connection.execute("DELETE FROM missing_artworks WHERE id = ?", (artwork_id,))
    connection.execute(
        "DELETE FROM former_ids WHERE artwork_id = ? OR former_id = ?",
        (artwork_id, artwork_id),
    )
    connection.execute("DELETE FROM curator_queue WHERE artwork_id = ?", (artwork_id,))
    connection.execute(
        "DELETE FROM list_suggestion_works WHERE artwork_id = ?", (artwork_id,)
    )
    tidy(connection)


def _read_present(
    connection: sqlite3.Connection, artwork_id: str
) -> ArtworkRecord | None:
    return next(iter(read_artworks(connection, [artwork_id])), None)


def _read_missing(
    connection: sqlite3.Connection, artwork_id: str
) -> ArtworkRecord | None:
    row = connection.execute(
        "SELECT * FROM missing_artworks WHERE id = ?", (artwork_id,)
    ).fetchone()
    if row is None:
        return None
    record = detailed_record(connection, row)
    places = read_places(connection, [artwork_id])[artwork_id]
    return replace(record, places=places)

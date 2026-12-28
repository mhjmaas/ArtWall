"""Merge scanned records and publish catalog snapshots with SQLite staging."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from itertools import count

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.codec import ARTWORK_TABLES, row_from_record
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.from_files import NamesFromFiles, add_names_of_new_works
from artwall.catalog.lists.on_works import entries_in_row, next_number
from artwall.catalog.matcher import Matches
from artwall.catalog.missing import Missing, count_missing
from artwall.catalog.records import detailed_record
from artwall.core.codes import ToldError, told

FILE_FACTS = (
    "id",
    "sha256",
    "relative_path",
    "width",
    "height",
    "orientation",
    "format",
    "file_size",
    "modified_at",
)
"""What an artwork has from its file alone, which every scan tells anew."""


@dataclass(frozen=True)
class CatalogCommit:
    """When the latest scan was published, and the number of artworks in it."""

    committed_at: float
    count: int
    missing: Missing
    # Goes up with every edit since then, too.
    snapshot: int


class NoArtFoundError(ToldError):
    """Raised instead of replacing a catalog with artwork by an empty one."""

    def __init__(self) -> None:
        super().__init__(
            told("no-art-found"), "No art was found, so the last catalog is kept"
        )


def merge_record(stored: ArtworkRecord, found: ArtworkRecord) -> ArtworkRecord:
    """Return what is stored about an artwork, with the facts of the file that was found
    for it."""
    return replace(stored, **{name: getattr(found, name) for name in FILE_FACTS})


def _stored_row(
    connection: sqlite3.Connection, artwork_id: str | None
) -> sqlite3.Row | None:
    """Return the row of an artwork, also of one that is missing."""
    for table in ARTWORK_TABLES if artwork_id is not None else ():
        row: sqlite3.Row | None = connection.execute(
            f"SELECT * FROM {table} WHERE id = ?", (artwork_id,)
        ).fetchone()
        if row is not None:
            return row
    return None


def load_details(
    connection: sqlite3.Connection, artwork_id: str | None
) -> ArtworkRecord | None:
    """Return what is stored about an artwork, also about one that is missing."""
    row = _stored_row(connection, artwork_id)
    return None if row is None else detailed_record(connection, row)


@dataclass
class Staged:
    """What a scan changes in the works, but for the facts about their files."""

    new: dict[int, ArtworkRecord] = field(default_factory=dict)
    """The new works, by their numbers."""
    copied: list[tuple[int, int]] = field(default_factory=list)
    """The number of each work that a changed copy became, after that of the one that it
    was a copy of."""


def stage_records(
    connection: sqlite3.Connection,
    records: Iterable[ArtworkRecord],
    matches: Matches,
    complete: Callable[[ArtworkRecord], ArtworkRecord],
) -> Staged:
    """Stage the row of each artwork of a scan while the previous catalog rows remain
    readable.

    What is stored about an artwork is copied as it is, but for the facts about its file.
    A new one is completed first, such as without the names that a user removed from the
    lists, and its names get their entries."""
    connection.execute("DROP TABLE IF EXISTS temp.staged_artworks")
    connection.execute(
        "CREATE TEMP TABLE staged_artworks AS SELECT * FROM artworks WHERE 0"
    )
    numbers = count(next_number(connection))
    staged = Staged()
    for record in records:
        previous = matches.previous(record.id)
        stored = _stored_row(connection, previous)
        if previous is None or stored is None:
            staged.new[next(numbers)] = complete(record)
            continue
        number: int = stored["number"]
        if previous != record.id and matches.goes_on.get(previous) != record.id:
            number = next(numbers)
            staged.copied.append((stored["number"], number))
        names_read = matches.follow_names(json.loads(stored["names_read"]))
        _stage(
            connection,
            {
                **dict(stored),
                **{name: getattr(record, name) for name in FILE_FACTS},
                "number": number,
                "names_read": json.dumps(names_read),
            },
        )
    add_names_of_new_works(connection, staged.new.values())
    ids = EntryIds(connection, find=NamesFromFiles(connection).find)
    for number, record in staged.new.items():
        entries = entries_in_row(connection, record, ids)
        _stage(connection, {**row_from_record(record, entries), "number": number})
    return staged


def _stage(connection: sqlite3.Connection, row: dict[str, object]) -> None:
    # Worked out for all artworks together, once their files are in the catalog.
    values = {**row, "catalog_order": 0, "search_paths": ""}
    connection.execute(
        f"INSERT INTO temp.staged_artworks ({', '.join(values)})"
        f" VALUES ({', '.join(f':{column}' for column in values)})",
        values,
    )


def remember_former_ids(
    connection: sqlite3.Connection, goes_on: Mapping[str, str]
) -> None:
    """Keep every former Artwork ID of the published artworks findable."""
    changes = [(new, old) for old, new in goes_on.items()]
    connection.executemany(
        "UPDATE former_ids SET artwork_id = ? WHERE artwork_id = ?", changes
    )
    connection.executemany(
        "INSERT OR REPLACE INTO former_ids (artwork_id, former_id) VALUES (?, ?)",
        changes,
    )
    connection.execute(
        "DELETE FROM former_ids WHERE former_id IN (SELECT id FROM artworks)"
        " OR (artwork_id NOT IN (SELECT id FROM artworks)"
        " AND artwork_id NOT IN (SELECT id FROM missing_artworks))"
    )


def snapshot_version(connection: sqlite3.Connection) -> int:
    """Return a number that changes with every published scan and every saved edit.

    It is read in the caller's transaction, so it always belongs to the artworks
    that the caller sees.
    """
    version: int = connection.execute("PRAGMA user_version").fetchone()[0]
    return version


def advance_snapshot(connection: sqlite3.Connection) -> None:
    """Change the snapshot number, after the artworks in this transaction."""
    connection.execute(f"PRAGMA user_version = {snapshot_version(connection) + 1}")


def committed_at(connection: sqlite3.Connection) -> float | None:
    """Return when the latest scan was published, or None before the first one."""
    row = connection.execute("SELECT committed_at FROM catalog_commit").fetchone()
    return None if row is None else float(row[0])


def last_commit(connection: sqlite3.Connection) -> CatalogCommit | None:
    """Return the latest commit, or None before the first one."""
    row = connection.execute(
        "SELECT committed_at, count FROM catalog_commit"
    ).fetchone()
    if row is None:
        return None
    return CatalogCommit(*row, count_missing(connection), snapshot_version(connection))


def publish_staged_records(connection: sqlite3.Connection) -> None:
    """Replace the live artworks with the staged ones."""
    connection.execute("DELETE FROM artworks")
    connection.execute("INSERT INTO artworks SELECT * FROM temp.staged_artworks")
    connection.execute("DROP TABLE temp.staged_artworks")


def note_commit(connection: sqlite3.Connection) -> None:
    """Keep when this scan was published, and with how many artworks."""
    connection.execute("DELETE FROM catalog_commit")
    connection.execute(
        "INSERT INTO catalog_commit SELECT ?, COUNT(*) FROM artworks", (time.time(),)
    )
    advance_snapshot(connection)

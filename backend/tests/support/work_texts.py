"""Test helpers for the texts of a work, for what no request writes or tells yet."""

from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from artwall.artworks.texts import Text, Texts
from artwall.artworks.work_texts import WorkPart, with_texts
from artwall.catalog.codec import ARTWORK_TABLES
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.texts.works import read_texts
from support.artist_names import catalog_of
from support.edit_requests import SUNSET


def give_texts(
    client: TestClient, part: WorkPart, path: str = SUNSET, **texts: Text
) -> None:
    """Give a detail of a work these texts by language, in place of all that it has."""
    with catalog_of(client) as connection:
        for table in ARTWORK_TABLES:
            for row in connection.execute(
                f"SELECT * FROM {table} WHERE relative_path = ?", (path,)
            ).fetchall():
                record = detailed_record(connection, row)
                update_record(connection, with_texts(record, part, texts), table)
        advance_snapshot(connection)


def stored_texts(client: TestClient, part: WorkPart, path: str = SUNSET) -> Texts:
    """Return every text that the catalog has of a detail, also of a missing work."""
    with catalog_of(client) as connection:
        number = _number(connection, path)
        return read_texts(connection, [number])[number][part]


def titled(client: TestClient, path: str = SUNSET) -> dict[str, str]:
    """Return the titles that the catalog has of a work, by language."""
    return {
        language: one.text
        for language, one in stored_texts(client, "title", path).items()
    }


def described(client: TestClient, path: str = SUNSET) -> dict[str, str]:
    """Return the descriptions that the catalog has of a work, by language."""
    return {
        language: one.text
        for language, one in stored_texts(client, "description", path).items()
    }


def _number(connection: sqlite3.Connection, path: str) -> int:
    number: int = connection.execute(
        "SELECT number FROM artworks WHERE relative_path = :path"
        " UNION SELECT number FROM missing_artworks WHERE relative_path = :path",
        {"path": path},
    ).fetchone()[0]
    return number

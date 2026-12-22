"""Catalogs of Artwall before identical files were one artwork, made row by row."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from support.recorded_catalog import put_back

# The last structure in which every file was an artwork of its own.
ONE_PER_FILE = 11
USER = {"type": "user"}
SOURCE = {"type": "source", "name": "Rijksmuseum", "link": "https://museum.example/1"}
CURATOR = {"type": "curator"}
# Copies of one file, in the order of the wall, and the artwork that they become.
HASH = "a" * 64
WORK = f"sha256:{HASH}"
FIRST, SECOND, THIRD = "A/Boat.png", "B/Boat.png", "C/Boat.png"
_LISTS = ("tags", "collections", "removed_tags", "removed_collections", "curator_steps")


def old_id(sha256: str, relative_path: str) -> str:
    """Return the Artwork ID that such a file had."""
    return f"sha256:{sha256}:{relative_path}"


class OldCatalog:
    """The tables of that structure, which start empty."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._files = 0

    def add(
        self,
        relative_path: str,
        sha256: str = HASH,
        *,
        missing: bool = False,
        origins: dict[str, Any] | None = None,
        **details: Any,
    ) -> str:
        """Add an artwork as that Artwall stored it, and return its ID."""
        self._files += 1
        name = relative_path.rpartition("/")[2].rpartition(".")[0]
        row: dict[str, Any] = {
            "id": old_id(sha256, relative_path),
            "sha256": sha256,
            "relative_path": relative_path,
            "title": name,
            "artist": None,
            "year": None,
            "favorite": 0,
            "width": 40,
            "height": 30,
            "orientation": None,
            "format": "PNG",
            "file_size": self._files,
            "modified_at": 1000.0 + self._files,
            "catalog_order": 0 if missing else self._files,
            "artist_key": "",
            "period": "",
            "tag_keys": "",
            "search_text": "",
            "style_key": "",
            "style": None,
            "kind": "other",
            "folder_kind": "other",
            "curation_status": "not-curated",
            "curators_notes": None,
            "curator_candidates": "[]",
            "description": None,
            **{name: [] for name in _LISTS},
            **details,
            "origins": json.dumps(origins or {}),
        }
        row |= {name: json.dumps(row[name]) for name in _LISTS}
        table = "missing_artworks" if missing else "artworks"
        self.connection.execute(
            f"INSERT INTO {table} ({', '.join(row)})"
            f" VALUES ({', '.join('?' * len(row))})",
            tuple(row.values()),
        )
        return str(row["id"])

    def mark(self, folder: str, kind: str) -> None:
        self.connection.execute(
            "INSERT INTO folder_marks (folder, kind) VALUES (?, ?)", (folder, kind)
        )

    def wait(self, artwork_id: str, place: int = 2, added: int = 0, **row: Any) -> None:
        """Let a work wait for the Curator."""
        values = {"artwork_id": artwork_id, "place": place, "added": added, **row}
        self.connection.execute(
            f"INSERT INTO curator_queue ({', '.join(values)})"
            f" VALUES ({', '.join('?' * len(values))})",
            tuple(values.values()),
        )
        self.connection.execute(
            "UPDATE artworks SET curation_status = 'waiting' WHERE id = ?",
            (artwork_id,),
        )

    def suggest(self, name: str, *artwork_ids: str) -> None:
        """Let a suggested style wait for the user, for some works."""
        key = name.lower()
        self.connection.execute(
            "INSERT INTO list_suggestions VALUES ('style', ?, ?, '', '', 0, 0)",
            (key, name),
        )
        self.connection.executemany(
            "INSERT INTO list_suggestion_works VALUES ('style', ?, ?)",
            [(key, artwork_id) for artwork_id in artwork_ids],
        )


@contextmanager
def old_catalog(data_dir: Path) -> Iterator[OldCatalog]:
    """Make an empty catalog of that structure, with the tables as a release had
    them."""
    put_back(ONE_PER_FILE, data_dir)
    connection = sqlite3.connect(data_dir / "catalog.sqlite3")
    try:
        for table in ("artworks", "missing_artworks", "curator_queue", "folder_marks"):
            connection.execute(f"DELETE FROM {table}")
        connection.execute("UPDATE file_names SET reading = 0")
        yield OldCatalog(connection)
        connection.execute(
            "UPDATE catalog_commit SET count = (SELECT count(*) FROM artworks)"
        )
        connection.commit()
    finally:
        connection.close()


Fill = Callable[[OldCatalog], None]
Upgrade = Callable[[Fill], TestClient]
"""Fills a catalog of that Artwall, and starts this one on it."""


def stored_work(client: TestClient, artwork_id: str) -> dict[str, Any]:
    """Return everything that is stored about an artwork."""
    response = client.get(f"/api/art/{artwork_id}")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found

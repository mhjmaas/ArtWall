"""Regression coverage for catalog schema migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from conftest import wait_for_initial_scan
from fastapi.testclient import TestClient

from artwall.config import Settings
from artwall.main import create_app


def test_existing_catalog_is_migrated_through_public_scan(
    art_root: Path, tmp_path: Path
) -> None:
    """Start with the previous schema and read defaults through the public API."""
    data_dir = tmp_path / "private-data"
    data_dir.mkdir()
    with sqlite3.connect(data_dir / "catalog.sqlite3") as connection:
        connection.executescript(
            """
            CREATE TABLE artworks (
                id TEXT PRIMARY KEY,
                sha256 TEXT NOT NULL,
                relative_path TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                artist TEXT,
                year INTEGER,
                width INTEGER,
                height INTEGER,
                orientation INTEGER,
                format TEXT,
                file_size INTEGER NOT NULL,
                modified_at REAL NOT NULL
            );
            INSERT INTO artworks (
                id, sha256, relative_path, title, file_size, modified_at
            ) VALUES ('old-id', 'old-hash', 'Albums/One.jpg', 'One', 1, 0);
            """
        )

    settings = Settings(art_root=art_root, data_dir=data_dir)
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        response = client.get("/api/art")

    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert all(item["tags"] == [] for item in items)
    assert all(item["collections"] == [] for item in items)

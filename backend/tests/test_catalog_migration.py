"""Regression coverage for catalog schema migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from conftest import make_image, wait_for_initial_scan

# isort: split
from fastapi.testclient import TestClient

# isort: split
from artwall.config import Settings
from artwall.main import create_app


def test_existing_catalog_is_migrated_through_public_scan(
    art_root: Path, tmp_path: Path
) -> None:
    """Start with the previous schema and read defaults through the public API."""
    source = art_root / "Albums" / "One.jpg"
    make_image(source, (10, 20, 30))
    source.with_suffix(".json").write_text(
        '{"title":"Sidecar title"}', encoding="utf-8"
    )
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
    assert all(item["favorite"] is False for item in items)
    migrated = next(item for item in items if item["relative_path"] == "Albums/One.jpg")
    assert migrated["title"] == "One"
    assert migrated["tags"] == []
    assert migrated["collections"] == []
    assert migrated["favorite"] is False


def test_existing_catalog_metadata_is_not_reimported_during_upgrade(
    art_root: Path, tmp_path: Path
) -> None:
    """Existing rows keep their values even when a conflicting sidecar exists."""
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
                id, sha256, relative_path, title, artist, year, width, height,
                orientation, format, file_size, modified_at
            ) VALUES (
                'old-id', 'old-hash', 'Albums/Sunset_One.jpg', 'Stored title',
                'Stored artist', 1999, 10, 20, NULL, 'JPEG', 1, 0
            );
            """
        )
    (art_root / "Albums" / "Sunset_One.json").write_text(
        '{"title":"Sidecar title","artist":"Sidecar artist","year":2024,'
        '"tags":["sidecar"],"collections":["SidecarCollection"]}',
        encoding="utf-8",
    )
    settings = Settings(art_root=art_root, data_dir=data_dir)

    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        response = client.get("/api/art")
        item = next(
            item
            for item in response.json()["items"]
            if item["relative_path"] == "Albums/Sunset_One.jpg"
        )
        old_detail = client.get("/api/art/old-id")
        new_detail = client.get(f"/api/art/{item['id']}")

    assert response.status_code == 200
    assert item["title"] == "Stored title"
    assert item["artist"] == "Stored artist"
    assert item["year"] == 1999
    assert item["tags"] == []
    assert item["collections"] == []
    assert item["favorite"] is False
    assert item["id"] == f"sha256:{item['sha256']}:{item['relative_path']}"
    assert old_detail.status_code == 404
    assert new_detail.status_code == 200

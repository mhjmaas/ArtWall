"""Metadata lifecycle coverage through the public rescan API."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TypedDict, cast

import pytest
from fastapi.testclient import TestClient

from conftest import make_image, wait_for_art


class ArtworkItem(TypedDict):
    id: str
    sha256: str
    relative_path: str
    title: str
    artist: str | None
    year: int | None
    tags: list[str]
    collections: list[str]
    file_size: int
    modified_at: float


def _validate_item(item: dict[object, object]) -> None:
    for field in ("id", "sha256", "relative_path", "title"):
        if not isinstance(item.get(field), str):
            raise TypeError(f"Artwork field {field} must be a string")
    if item.get("artist") is not None and not isinstance(item["artist"], str):
        raise TypeError("Artwork artist must be a string or null")
    year = item.get("year")
    if year is not None and (isinstance(year, bool) or not isinstance(year, int)):
        raise TypeError("Artwork year must be an integer or null")
    for field in ("tags", "collections"):
        value = item.get(field)
        if not isinstance(value, list) or not all(
            isinstance(entry, str) for entry in value
        ):
            raise TypeError(f"Artwork field {field} must be a string array")
    file_size = item.get("file_size")
    if isinstance(file_size, bool) or not isinstance(file_size, int):
        raise TypeError("Artwork file size must be an integer")
    modified_at = item.get("modified_at")
    if isinstance(modified_at, bool) or not isinstance(modified_at, (int, float)):
        raise TypeError("Artwork modification time must be numeric")


def _artwork(payload: object, relative_path: str) -> ArtworkItem:
    if not isinstance(payload, dict):
        raise TypeError("Artwork page must be an object")
    items = payload.get("items")
    if not isinstance(items, list):
        raise TypeError("Artwork page items must be a list")
    for item in items:
        if not isinstance(item, dict):
            raise TypeError("Artwork item must be an object")
        if item.get("relative_path") != relative_path:
            continue
        _validate_item(item)
        return cast(ArtworkItem, item)
    raise AssertionError(f"Artwork not found: {relative_path}")


def test_existing_artwork_preserves_imported_metadata_after_sidecar_change(
    client: TestClient, art_root: Path
) -> None:
    """A later sidecar edit cannot replace metadata imported at first discovery."""
    source = art_root / "Albums" / "Late.jpg"
    make_image(source, (10, 20, 30))
    sidecar = source.with_suffix(".json")
    sidecar.write_text(
        '{"title":"Curated title","artist":"Curated artist","year":2024,'
        '"tags":["curated"],"collections":["Favorites"]}',
        encoding="utf-8",
    )

    first = client.post("/api/rescan").json()
    first_item = _artwork(first, "Albums/Late.jpg")
    assert first_item["title"] == "Curated title"

    sidecar.write_text(
        '{"title":"Changed title","artist":"Changed artist","year":2030,'
        '"tags":["changed"],"collections":["Changed"]}',
        encoding="utf-8",
    )
    second = client.post("/api/rescan").json()
    second_item = _artwork(second, "Albums/Late.jpg")

    assert second_item["title"] == "Curated title"
    assert second_item["artist"] == "Curated artist"
    assert second_item["year"] == 2024
    assert second_item["tags"] == ["curated"]
    assert second_item["collections"] == ["Favorites"]


def test_changed_bytes_preserve_metadata_and_refresh_file_fields(
    client: TestClient, art_root: Path
) -> None:
    """Content changes refresh file fields without resetting curated metadata."""
    source = art_root / "Albums" / "Changed.jpg"
    make_image(source, (10, 20, 30))
    sidecar = source.with_suffix(".json")
    sidecar.write_text(
        '{"title":"Curated title","artist":"Curated artist","year":2024,'
        '"tags":["curated"],"collections":["Favorites"]}',
        encoding="utf-8",
    )
    first = client.post("/api/rescan").json()
    first_item = _artwork(first, "Albums/Changed.jpg")

    make_image(source, (200, 100, 50))
    sidecar.write_text('{"title":"Changed title"}', encoding="utf-8")
    second = client.post("/api/rescan").json()
    second_item = _artwork(second, "Albums/Changed.jpg")

    assert second_item["sha256"] != first_item["sha256"]
    assert second_item["id"] != first_item["id"]
    assert client.get(f"/api/art/{first_item['id']}").status_code == 404
    assert client.get(f"/api/art/{second_item['id']}").status_code == 200
    assert second_item["file_size"] == source.stat().st_size
    assert second_item["modified_at"] == source.stat().st_mtime
    assert second_item["title"] == "Curated title"
    assert second_item["artist"] == "Curated artist"
    assert second_item["year"] == 2024
    assert second_item["tags"] == ["curated"]
    assert second_item["collections"] == ["Favorites"]


def test_sidecar_added_after_discovery_is_not_read_on_rescan(
    client: TestClient,
    art_root: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A late sidecar is neither imported nor parsed on a manual rescan."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    before = _artwork(client.get("/api/art").json(), "Albums/Sunset_One.jpg")
    source.with_suffix(".json").write_text("{not valid JSON", encoding="utf-8")
    caplog.clear()

    with caplog.at_level(logging.WARNING):
        response = client.post("/api/rescan")

    assert response.status_code == 200
    after = _artwork(response.json(), "Albums/Sunset_One.jpg")
    assert after["title"] == before["title"]
    assert after["tags"] == before["tags"]
    assert "Ignoring sidecar" not in caplog.text


def test_rename_preserves_metadata_with_a_new_public_artwork_id(
    client: TestClient, art_root: Path
) -> None:
    """Metadata follows a rename even though the public ID is path-dependent."""
    source = art_root / "Albums" / "Move.jpg"
    make_image(source, (10, 20, 30))
    source.with_suffix(".json").write_text(
        '{"title":"Curated title","artist":"Curated artist","year":2024,'
        '"tags":["curated"],"collections":["Favorites"]}',
        encoding="utf-8",
    )
    first = client.post("/api/rescan").json()
    first_item = _artwork(first, "Albums/Move.jpg")

    moved = art_root / "Albums" / "Renamed.jpg"
    source.rename(moved)
    second = client.post("/api/rescan").json()
    moved_item = _artwork(second, "Albums/Renamed.jpg")

    assert moved_item["sha256"] == first_item["sha256"]
    assert moved_item["id"] != first_item["id"]
    assert moved_item["title"] == "Curated title"
    assert moved_item["artist"] == "Curated artist"
    assert moved_item["year"] == 2024
    assert moved_item["tags"] == ["curated"]
    assert moved_item["collections"] == ["Favorites"]
    assert client.get(f"/api/art/{first_item['id']}").status_code == 404
    assert client.get(f"/api/art/{moved_item['id']}").status_code == 200


def test_duplicate_rename_preserves_the_matched_artworks_metadata(
    client: TestClient, art_root: Path
) -> None:
    """A duplicate rename keeps distinct IDs and the correct stored metadata."""
    first_source = art_root / "Albums" / "DuplicateA.jpg"
    second_source = art_root / "Albums" / "DuplicateB.jpg"
    make_image(first_source, (10, 20, 30))
    second_source.write_bytes(first_source.read_bytes())
    first_source.with_suffix(".json").write_text(
        '{"title":"A title"}', encoding="utf-8"
    )
    second_source.with_suffix(".json").write_text(
        '{"title":"B title"}', encoding="utf-8"
    )
    first = client.post("/api/rescan").json()
    first_a = _artwork(first, "Albums/DuplicateA.jpg")
    first_b = _artwork(first, "Albums/DuplicateB.jpg")
    assert first_a["sha256"] == first_b["sha256"]

    moved = art_root / "Albums" / "DuplicateC.jpg"
    second_source.rename(moved)
    second = client.post("/api/rescan").json()
    second_a = _artwork(second, "Albums/DuplicateA.jpg")
    second_c = _artwork(second, "Albums/DuplicateC.jpg")

    assert second_a["title"] == "A title"
    assert second_c["title"] == "B title"
    assert second_a["id"] != second_c["id"]
    assert second_c["id"] != first_b["id"]


def test_automatic_rescan_preserves_metadata_after_sidecar_and_bytes_change(
    client: TestClient, art_root: Path
) -> None:
    """Watcher-driven scans preserve metadata across sidecar and byte edits."""
    source = art_root / "Albums" / "Automatic.jpg"
    source.parent.mkdir(parents=True, exist_ok=True)
    sidecar = source.with_suffix(".json")
    sidecar.write_text(
        '{"title":"Curated title","artist":"Curated artist","year":2024,'
        '"tags":["curated"],"collections":["Favorites"]}',
        encoding="utf-8",
    )
    make_image(source, (10, 20, 30))
    first = wait_for_art(
        client,
        lambda payload: any(
            item["relative_path"] == "Albums/Automatic.jpg"
            and item["title"] == "Curated title"
            for item in payload["items"]
        ),
    )
    first_item = _artwork(first, "Albums/Automatic.jpg")

    make_image(source, (200, 100, 50))
    sidecar.write_text('{"title":"Changed title"}', encoding="utf-8")
    second = wait_for_art(
        client,
        lambda payload: any(
            item["relative_path"] == "Albums/Automatic.jpg"
            and item["sha256"] != first_item["sha256"]
            for item in payload["items"]
        ),
    )
    second_item = _artwork(second, "Albums/Automatic.jpg")

    assert second_item["title"] == "Curated title"
    assert second_item["artist"] == "Curated artist"
    assert second_item["year"] == 2024
    assert second_item["tags"] == ["curated"]
    assert second_item["collections"] == ["Favorites"]

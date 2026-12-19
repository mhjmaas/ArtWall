"""Public API tests for catalog scanning and artwork routes."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from urllib.parse import quote

from conftest import file_snapshot, make_image
from fastapi.testclient import TestClient

from artwall.config import Settings


def test_scan_catalogs_supported_artwork_without_modifying_originals(
    client: TestClient, art_root: Path
) -> None:
    before = file_snapshot(art_root)

    response = client.post("/api/rescan")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["count"] == 3
    assert payload["total"] == 3
    assert {item["relative_path"] for item in payload["items"]} == {
        "Albums/Copy.jpg",
        "Albums/Nested/Blue-Ray.png",
        "Albums/Sunset_One.jpg",
    }

    for item in payload["items"]:
        original = art_root / item["relative_path"]
        digest = hashlib.sha256(original.read_bytes()).hexdigest()
        assert item["sha256"] == digest
        assert digest in item["id"]
        assert item["relative_path"] in item["id"]
        assert item["thumbnail_url"].startswith("/api/art/thumbnail?")
        assert item["original_url"].startswith("/api/art/original?")

    copy = next(
        item for item in payload["items"] if item["relative_path"] == "Albums/Copy.jpg"
    )
    sunset = next(
        item
        for item in payload["items"]
        if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    assert copy["sha256"] == sunset["sha256"]
    assert copy["id"] != sunset["id"]

    assert file_snapshot(art_root) == before
    assert (art_root / "thumbnails" / "cached.jpg").stat().st_mtime_ns == before[
        "thumbnails/cached.jpg"
    ][1]


def test_rescan_rehashes_files_with_unchanged_size_and_mtime(
    client: TestClient, art_root: Path
) -> None:
    """Content identity is refreshed even when file metadata looks unchanged."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    original_bytes = source.read_bytes()
    original_stat = source.stat()
    original_hash = hashlib.sha256(original_bytes).hexdigest()
    changed_bytes = bytes([original_bytes[0] ^ 0xFF]) + original_bytes[1:]
    source.write_bytes(changed_bytes)
    os.utime(
        source,
        ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns),
    )
    assert source.stat().st_size == original_stat.st_size
    assert source.stat().st_mtime_ns == original_stat.st_mtime_ns

    response = client.post("/api/rescan")
    assert response.status_code == 200
    item = next(
        item
        for item in response.json()["items"]
        if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    assert item["sha256"] == hashlib.sha256(changed_bytes).hexdigest()
    assert item["sha256"] != original_hash


def test_rescan_is_stable_and_art_list_is_bounded(
    client: TestClient, art_root: Path
) -> None:
    first_scan = client.post("/api/rescan").json()
    first_ids = {item["id"] for item in first_scan["items"]}

    second_scan = client.post("/api/rescan").json()
    assert {item["id"] for item in second_scan["items"]} == first_ids

    for index in range(50):
        make_image(art_root / "Many" / f"Piece_{index:02d}.png", (index, 20, 30))
    assert client.post("/api/rescan").status_code == 200

    first_page = client.get("/api/art", params={"limit": 2, "offset": 0}).json()
    second_page = client.get("/api/art", params={"limit": 2, "offset": 2}).json()

    assert first_page["total"] == 53
    assert first_page["limit"] == 2
    assert first_page["offset"] == 0
    assert first_page["next_offset"] == 2
    assert first_page["has_more"] is True
    assert len(first_page["items"]) == 2
    assert len(second_page["items"]) == 2
    assert {item["id"] for item in first_page["items"]}.isdisjoint(
        item["id"] for item in second_page["items"]
    )

    default_page = client.get("/api/art").json()
    assert default_page["limit"] == 48
    assert len(default_page["items"]) == 48
    assert default_page["total"] == 53


def test_thumbnail_and_original_routes_keep_source_bytes(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    item = client.post("/api/rescan").json()["items"][0]
    source = art_root / item["relative_path"]
    before = source.read_bytes()

    thumbnail = client.get(item["thumbnail_url"])
    original = client.get(item["original_url"])

    assert thumbnail.status_code == 200
    assert thumbnail.headers["content-type"].startswith("image/webp")
    assert thumbnail.content
    assert original.status_code == 200
    assert original.content == before
    assert source.read_bytes() == before
    assert any(settings.data_dir.rglob("*.webp"))


def test_detail_route_returns_one_catalog_entry(
    client: TestClient, art_root: Path
) -> None:
    """Return one catalog entry with its file and image metadata."""
    item = client.post("/api/rescan").json()["items"][0]
    source = art_root / item["relative_path"]

    response = client.get(f"/api/art/{item['id']}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == item["id"]
    assert payload["relative_path"] == item["relative_path"]
    assert payload["filename"] == source.name
    assert payload["folder"] == source.parent.relative_to(art_root).as_posix()
    assert payload["width"] == 32
    assert payload["height"] == 24
    assert payload["format"] == "JPEG"
    assert payload["file_size"] == source.stat().st_size
    assert payload["modified_at"] == source.stat().st_mtime
    assert payload["original_url"].startswith("/api/art/original?")


def test_detail_page_route_serves_app_for_direct_navigation(
    client: TestClient,
) -> None:
    """Serve the app shell for a directly opened detail URL."""
    item = client.post("/api/rescan").json()["items"][0]

    response = client.get(f"/artwork/{quote(item['id'], safe='')}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<div id="root"></div>' in response.text

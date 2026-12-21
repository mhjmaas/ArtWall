from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from support.client import rescan
from support.files import cache_files, make_image, thumbnail_folder


def test_thumbnail_uses_current_source_bytes_without_a_rescan(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """A source edit creates a new key even before a catalog rescan."""
    item = next(
        item
        for item in rescan(client)["items"]
        if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )
    source = art_root / item["relative_path"]

    first = client.get(item["thumbnail_url"])
    assert first.status_code == 200
    first_cache = cache_files(settings)
    assert len(first_cache) == 1

    make_image(source, (200, 10, 20))
    second = client.get(item["thumbnail_url"])

    assert second.status_code == 200
    assert second.content != first.content
    assert len(cache_files(settings)) == 2
    with Image.open(BytesIO(second.content)) as image:
        pixel = image.convert("RGB").getpixel((0, 0))
    assert isinstance(pixel, tuple)
    assert len(pixel) == 3
    red, green, blue = pixel
    assert red > green
    assert red > blue


def test_removed_artwork_serves_no_thumbnail_while_duplicate_remains(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """Removing one duplicate invalidates only its own Artwork ID."""
    items = rescan(client)["items"]
    sunset = next(
        item for item in items if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    copy = next(item for item in items if item["relative_path"] == "Albums/Copy.jpg")
    assert client.get(sunset["thumbnail_url"]).status_code == 200
    assert client.get(copy["thumbnail_url"]).status_code == 200
    assert len(cache_files(settings)) == 1

    (art_root / sunset["relative_path"]).unlink()

    assert client.get(sunset["thumbnail_url"]).status_code == 404
    assert client.post("/api/rescan").status_code == 200
    assert client.get(sunset["thumbnail_url"]).status_code == 404
    remaining = client.get(copy["thumbnail_url"])
    assert remaining.status_code == 200
    assert len(cache_files(settings)) == 1


def test_cache_reuses_content_across_duplicates_and_renames(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """Identical bytes share a path-independent cache entry."""
    items = rescan(client)["items"]
    sunset = next(
        item for item in items if item["relative_path"] == "Albums/Sunset_One.jpg"
    )
    copy = next(item for item in items if item["relative_path"] == "Albums/Copy.jpg")

    first = client.get(sunset["thumbnail_url"])
    duplicate = client.get(copy["thumbnail_url"])

    assert first.status_code == 200
    assert duplicate.status_code == 200
    assert duplicate.content == first.content
    assert len(cache_files(settings)) == 1
    cached = cache_files(settings)[0]

    moved_path = art_root / "Albums" / "Moved.jpg"
    (art_root / sunset["relative_path"]).rename(moved_path)
    assert client.post("/api/rescan").status_code == 200
    moved = next(
        item
        for item in client.get("/api/art").json()["items"]
        if item["relative_path"] == "Albums/Moved.jpg"
    )
    assert moved["sha256"] == sunset["sha256"]
    assert moved["id"] != sunset["id"]

    moved_thumbnail = client.get(moved["thumbnail_url"])
    assert moved_thumbnail.status_code == 200
    assert moved_thumbnail.content == first.content
    assert cache_files(settings) == [cached]
    assert client.get(sunset["thumbnail_url"]).status_code == 404


def test_thumbnail_generation_is_webp_with_1280_pixel_longest_edge(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """The API emits a bounded-edge WebP and cleans temporary files."""
    source = art_root / "Large.png"
    Image.new("RGB", (2000, 1000), (20, 100, 180)).save(source)
    item = next(
        item
        for item in rescan(client)["items"]
        if item["relative_path"] == "Large.png"
    )

    response = client.get(item["thumbnail_url"])

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/webp")
    assert response.headers["cache-control"] == "no-cache"
    with Image.open(BytesIO(response.content)) as image:
        assert image.format == "WEBP"
        assert image.size == (1280, 640)
    assert len(cache_files(settings)) == 1
    assert not list(thumbnail_folder(settings).glob(".thumbnail-*"))


def test_thumbnail_never_enlarges_a_small_original(client: TestClient) -> None:
    """A picture smaller than a thumbnail keeps its size."""
    item = client.get("/api/art").json()["items"][0]
    with Image.open(BytesIO(client.get(item["thumbnail_url"]).content)) as image:
        assert image.size == (32, 24)


def test_metadata_only_changes_do_not_invalidate_image_cache(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """Sidecar, favorite, and timestamp changes retain the source-byte cache key."""
    item = next(
        item
        for item in rescan(client)["items"]
        if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )
    first = client.get(item["thumbnail_url"])
    assert first.status_code == 200
    cached = cache_files(settings)[0]
    source = art_root / item["relative_path"]

    source.with_suffix(".json").write_text(
        '{"title": "Curated title"}', encoding="utf-8"
    )
    source.touch()
    favorited = client.put(f"/api/art/{item['id']}/favorite", json={"favorite": True})
    assert favorited.status_code == 200
    assert client.post("/api/rescan").status_code == 200
    refreshed = next(
        item
        for item in client.get("/api/art").json()["items"]
        if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )

    second = client.get(refreshed["thumbnail_url"])
    assert second.status_code == 200
    assert second.content == first.content
    assert cache_files(settings) == [cached]

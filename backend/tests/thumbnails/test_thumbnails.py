from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from support.client import rescan
from support.copies import copy_to
from support.edit_requests import SUNSET
from support.files import (
    cache_files,
    make_huge_picture,
    make_image,
    thumbnail_folder,
)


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


def test_a_removed_copy_leaves_the_thumbnail(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """Before and after the scan that notices it, and until the last one is gone."""
    copy_to(art_root, SUNSET, "Zoo/Evening.jpg")
    sunset = next(
        item for item in rescan(client)["items"] if item["relative_path"] == SUNSET
    )
    first = client.get(sunset["thumbnail_url"])
    assert first.status_code == 200

    (art_root / SUNSET).unlink()

    assert client.get(sunset["thumbnail_url"]).content == first.content
    assert client.post("/api/rescan").status_code == 200
    assert client.get(sunset["thumbnail_url"]).content == first.content
    assert len(cache_files(settings)) == 1

    (art_root / "Zoo" / "Evening.jpg").unlink()

    assert client.get(sunset["thumbnail_url"]).status_code == 404
    assert client.post("/api/rescan").status_code == 200
    assert client.get(sunset["thumbnail_url"]).status_code == 404


def test_cache_reuses_content_after_a_rename(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """Identical bytes share a path-independent cache entry."""
    sunset = next(
        item for item in rescan(client)["items"] if item["relative_path"] == SUNSET
    )
    first = client.get(sunset["thumbnail_url"])
    assert first.status_code == 200
    [cached] = cache_files(settings)

    (art_root / SUNSET).rename(art_root / "Albums" / "Moved.jpg")
    moved = next(
        item
        for item in rescan(client)["items"]
        if item["relative_path"] == "Albums/Moved.jpg"
    )

    assert moved["thumbnail_url"] == sunset["thumbnail_url"]
    assert client.get(moved["thumbnail_url"]).content == first.content
    assert cache_files(settings) == [cached]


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


def test_a_picture_too_large_to_open_has_no_thumbnail(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """The original can still be asked for."""
    make_huge_picture(art_root / "Huge.png")
    items = rescan(client)["items"]
    huge = next(item for item in items if item["relative_path"] == "Huge.png")

    response = client.get(huge["thumbnail_url"])

    assert response.status_code == 422
    assert response.json() == {"detail": {"code": "thumbnail-not-made", "values": {}}}
    assert cache_files(settings) == []
    assert client.get(huge["original_url"]).status_code == 200


def test_a_picture_whose_file_is_gone(client: TestClient, art_root: Path) -> None:
    """A drive can go before the next scan notices."""
    item = client.get("/api/art").json()["items"][0]
    art_root.rename(art_root.with_name("away"))

    for url in (item["thumbnail_url"], item["original_url"]):
        response = client.get(url)
        assert response.status_code == 404
        assert response.json() == {
            "detail": {"code": "picture-file-missing", "values": {}}
        }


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

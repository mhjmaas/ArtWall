from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from artwall.thumbnails import store as thumbnails
from artwall.thumbnails.files import ThumbnailFiles
from artwall.thumbnails.store import ThumbnailStore
from support.client import rescan
from support.files import (
    cache_files,
    make_huge_picture,
    make_image,
    thumbnail_folder,
)


def test_missing_and_corrupt_cache_entries_regenerate(
    client: TestClient, settings: Settings
) -> None:
    """Missing and damaged cache files are regenerated from the source."""
    item = rescan(client)["items"][0]
    first = client.get(item["thumbnail_url"])
    assert first.status_code == 200
    cached = cache_files(settings)[0]

    cached.write_bytes(b"not a webp")
    repaired = client.get(item["thumbnail_url"])
    assert repaired.status_code == 200
    with Image.open(BytesIO(repaired.content)) as image:
        image.load()
    assert len(cache_files(settings)) == 1

    cached.unlink()
    regenerated = client.get(item["thumbnail_url"])
    assert regenerated.status_code == 200
    with Image.open(BytesIO(regenerated.content)) as image:
        image.load()
    assert len(cache_files(settings)) == 1
    assert not list(thumbnail_folder(settings).glob(".thumbnail-*"))


def test_concurrent_misses_coalesce_generation(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Callers that miss the same thumbnail share one rendering."""
    item = rescan(client)["items"][0]
    original_render = thumbnails.render_webp
    original_using = ThumbnailFiles.using
    arrived = threading.Barrier(6)
    renders = 0

    def use_together(files: ThumbnailFiles, sha256: str):
        arrived.wait(timeout=5)
        return original_using(files, sha256)

    def counting_render(opened: Image.Image, max_edge: int) -> bytes:
        nonlocal renders
        renders += 1
        return original_render(opened, max_edge)

    monkeypatch.setattr(ThumbnailFiles, "using", use_together)
    monkeypatch.setattr(thumbnails, "render_webp", counting_render)

    def fetch(_: int):
        request_client = TestClient(client.app)
        try:
            return request_client.get(item["thumbnail_url"])
        finally:
            request_client.close()

    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(fetch, index) for index in range(6)]
        responses = [future.result(timeout=5) for future in futures]

    assert renders == 1
    assert all(response.status_code == 200 for response in responses)
    assert len({response.content for response in responses}) == 1
    assert len(cache_files(settings)) == 1
    with Image.open(cache_files(settings)[0]) as image:
        assert image.format == "WEBP"
        image.load()
    assert not list(thumbnail_folder(settings).glob(".thumbnail-*"))


def test_wrong_format_cache_entry_is_regenerated(
    client: TestClient, settings: Settings
) -> None:
    """A readable non-WebP cache file is treated as damaged."""
    item = rescan(client)["items"][0]
    assert client.get(item["thumbnail_url"]).status_code == 200
    cached = cache_files(settings)[0]
    png = BytesIO()
    Image.new("RGB", (32, 24), (1, 2, 3)).save(png, format="PNG")
    cached.write_bytes(png.getvalue())

    response = client.get(item["thumbnail_url"])

    assert response.status_code == 200
    with Image.open(BytesIO(response.content)) as image:
        assert image.format == "WEBP"
    with Image.open(cached) as image:
        assert image.format == "WEBP"


def test_cache_entry_too_large_to_open_is_regenerated(
    client: TestClient, settings: Settings, tmp_path: Path
) -> None:
    """As when damage to a cache file changed the size that it tells."""
    item = rescan(client)["items"][0]
    first = client.get(item["thumbnail_url"])
    (cached,) = cache_files(settings)
    make_huge_picture(tmp_path / "huge.png")
    cached.write_bytes((tmp_path / "huge.png").read_bytes())

    response = client.get(item["thumbnail_url"])

    assert response.status_code == 200
    assert response.content == first.content
    assert cached.read_bytes() == first.content


def test_header_valid_corrupt_webp_cache_entry_is_regenerated(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """A WebP that passes verify but cannot decode is treated as damaged."""
    source = art_root / "Corrupt.png"
    Image.new("RGB", (300, 200), (20, 100, 180)).save(source)
    item = next(
        item
        for item in rescan(client)["items"]
        if item["relative_path"] == "Corrupt.png"
    )
    assert client.get(item["thumbnail_url"]).status_code == 200
    cached = cache_files(settings)[0]
    damaged = bytearray(cached.read_bytes())
    damaged[30] ^= 0xFF
    cached.write_bytes(damaged)

    response = client.get(item["thumbnail_url"])

    assert response.status_code == 200
    with Image.open(BytesIO(response.content)) as image:
        image.load()
        assert image.format == "WEBP"


def test_cache_hit_rechecks_source_and_retries(
    client: TestClient,
    art_root: Path,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A source change during cache validation cannot return the old hit."""
    item = next(
        item
        for item in rescan(client)["items"]
        if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )
    first = client.get(item["thumbnail_url"])
    assert first.status_code == 200
    source = art_root / item["relative_path"]
    original_check = ThumbnailStore._is_intact
    changed = False

    def change_after_check(content: bytes) -> bool:
        nonlocal changed
        intact = original_check(content)
        if intact and not changed:
            changed = True
            make_image(source, (200, 10, 20))
        return intact

    monkeypatch.setattr(ThumbnailStore, "_is_intact", staticmethod(change_after_check))
    response = client.get(item["thumbnail_url"])

    assert response.status_code == 200
    assert response.content != first.content
    assert len(cache_files(settings)) == 2
    with Image.open(BytesIO(response.content)) as image:
        pixel = image.convert("RGB").getpixel((0, 0))
    assert isinstance(pixel, tuple)
    red, green, blue = pixel
    assert red > green
    assert red > blue

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import pytest
from conftest import cache_files, make_image
from fastapi.testclient import TestClient
from PIL import Image

from artwall.config import Settings
from artwall.thumbnails import ThumbnailStore


def test_missing_and_corrupt_cache_entries_regenerate(
    client: TestClient, settings: Settings
) -> None:
    """Missing and damaged cache files are regenerated from the source."""
    item = client.post("/api/rescan").json()["items"][0]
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
    assert not list((settings.data_dir / "thumbnails").glob(".thumbnail-*"))


def test_concurrent_misses_coalesce_generation(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A miss barrier proves all callers share one renderer invocation."""
    item = client.post("/api/rescan").json()["items"][0]
    original_valid = ThumbnailStore._valid_cache_file
    original_write = ThumbnailStore._write_thumbnail
    generations = 0
    misses = 0
    lock = threading.Lock()
    miss_barrier = threading.Barrier(6)
    generation_started = threading.Event()
    release_generation = threading.Event()

    def counting_miss(path: Path) -> bool:
        nonlocal misses
        valid = original_valid(path)
        if valid:
            return True
        with lock:
            misses += 1
            initial_miss = misses <= 6
        if initial_miss:
            miss_barrier.wait(timeout=5)
        return False

    def controlled_write(source_file, temporary):
        nonlocal generations
        with lock:
            generations += 1
        generation_started.set()
        assert release_generation.wait(timeout=5)
        original_write(source_file, temporary)

    monkeypatch.setattr(
        ThumbnailStore, "_valid_cache_file", staticmethod(counting_miss)
    )
    monkeypatch.setattr(
        ThumbnailStore, "_write_thumbnail", staticmethod(controlled_write)
    )

    def fetch(_: int):
        request_client = TestClient(client.app)
        try:
            return request_client.get(item["thumbnail_url"])
        finally:
            request_client.close()

    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(fetch, index) for index in range(6)]
        assert generation_started.wait(timeout=5)
        release_generation.set()
        responses = [future.result(timeout=5) for future in futures]

    assert generations == 1
    assert all(response.status_code == 200 for response in responses)
    assert len({response.content for response in responses}) == 1
    assert len(cache_files(settings)) == 1
    with Image.open(cache_files(settings)[0]) as image:
        assert image.format == "WEBP"
        image.load()
    assert not list((settings.data_dir / "thumbnails").glob(".thumbnail-*"))


def test_wrong_format_cache_entry_is_regenerated(
    client: TestClient, settings: Settings
) -> None:
    """A readable non-WebP cache file is treated as damaged."""
    item = client.post("/api/rescan").json()["items"][0]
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


def test_header_valid_corrupt_webp_cache_entry_is_regenerated(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """A WebP that passes verify but cannot decode is treated as damaged."""
    source = art_root / "Corrupt.png"
    Image.new("RGB", (300, 200), (20, 100, 180)).save(source)
    item = next(
        item
        for item in client.post("/api/rescan").json()["items"]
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
        for item in client.post("/api/rescan").json()["items"]
        if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )
    first = client.get(item["thumbnail_url"])
    assert first.status_code == 200
    source = art_root / item["relative_path"]
    original_valid = ThumbnailStore._valid_cache_file
    changed = False

    def change_after_valid_cache(path: Path) -> bool:
        nonlocal changed
        valid = original_valid(path)
        if valid and not changed:
            changed = True
            make_image(source, (200, 10, 20))
        return valid

    monkeypatch.setattr(
        ThumbnailStore, "_valid_cache_file", staticmethod(change_after_valid_cache)
    )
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

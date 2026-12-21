"""How often a thumbnail reads its original, which may be on a network share."""

from __future__ import annotations

import os
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.art_root.watcher import ImageChangeHandler
from artwall.core.config import Settings
from artwall.thumbnails import store as thumbnails
from artwall.thumbnails.files import ThumbnailFiles
from support.client import ClientFactory
from support.files import cache_files, make_image


def test_stored_thumbnail_reads_its_original_once(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A thumbnail that is there takes one hash, and nothing is rendered."""
    item = client.get("/api/art").json()["items"][0]
    first = client.get(item["thumbnail_url"])
    digests = 0
    file_digest = thumbnails.hashlib.file_digest

    def counting_digest(*args):
        nonlocal digests
        digests += 1
        return file_digest(*args)

    def refuse(*_: object) -> None:
        raise AssertionError("The original was read again")

    monkeypatch.setattr(thumbnails.hashlib, "file_digest", counting_digest)
    monkeypatch.setattr(thumbnails.ThumbnailStore, "_render", refuse)
    assert client.get(item["thumbnail_url"]).content == first.content
    assert digests == 1


def test_change_that_looks_the_same_is_never_stored_under_the_old_hash(
    client: TestClient,
    art_root: Path,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file is rewritten between hashing and rendering, with its size and time."""
    source = art_root / "Albums" / "Nested" / "Blue-Ray.png"
    item = next(
        item
        for item in client.get("/api/art").json()["items"]
        if item["relative_path"] == "Albums/Nested/Blue-Ray.png"
    )
    before = source.stat()
    make_image(art_root / "red.tmp.png", (200, 10, 20))
    red = (art_root / "red.tmp.png").read_bytes()
    # Data after the end of a PNG is ignored, which makes the sizes equal.
    size = max(before.st_size, len(red))
    source.write_bytes(source.read_bytes().ljust(size, b"\0"))
    os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
    read = ThumbnailFiles.read
    hashes: list[str] = []

    def change_before_rendering(files: ThumbnailFiles, sha256: str) -> bytes | None:
        content = read(files, sha256)
        if not hashes:
            source.write_bytes(red.ljust(size, b"\0"))
            os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
        hashes.append(sha256)
        return content

    monkeypatch.setattr(ThumbnailFiles, "read", change_before_rendering)
    response = client.get(item["thumbnail_url"])

    with Image.open(BytesIO(response.content)) as image:
        red_value, _, blue_value = image.convert("RGB").getpixel((0, 0))
    assert red_value > blue_value
    assert len(set(hashes)) == 2
    assert not any(hashes[0] in path.name for path in cache_files(settings))


def test_original_that_looks_as_scanned_is_not_read(
    client_factory: ClientFactory, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stored thumbnail needs no original, and Rescan art corrects a wrong one."""
    source = art_root / "Albums" / "Nested" / "Blue-Ray.png"
    red = art_root.with_name("red.png")
    make_image(red, (200, 10, 20))
    size = max(source.stat().st_size, red.stat().st_size)
    # Data after the end of a PNG is ignored, which makes the sizes equal.
    source.write_bytes(source.read_bytes().ljust(size, b"\0"))
    os.utime(source, (1_000_000_000, 1_000_000_000))

    def picture(client: TestClient) -> bytes:
        items = client.get("/api/art").json()["items"]
        item = next(item for item in items if "Blue-Ray" in item["relative_path"])
        response = client.get(item["thumbnail_url"])
        assert response.status_code == 200
        return response.content

    def refuse(*_: object) -> None:
        raise AssertionError("The original was read")

    # Events would have the change found right away, but a share gives none.
    monkeypatch.setattr(ImageChangeHandler, "on_any_event", lambda self, event: None)
    with client_factory() as client:
        blue = picture(client)
        with monkeypatch.context() as patch:
            patch.setattr(thumbnails.hashlib, "file_digest", refuse)
            patch.setattr(thumbnails.ThumbnailStore, "_render", refuse)
            assert picture(client) == blue

        source.write_bytes(red.read_bytes().ljust(size, b"\0"))
        os.utime(source, (1_000_000_000, 1_000_000_000))
        assert picture(client) == blue
        assert client.post("/api/rescan").status_code == 200
        assert picture(client) != blue


def test_missing_thumbnail_of_an_unseen_change_shows_the_current_picture(
    client_factory: ClientFactory,
    art_root: Path,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Making one reads the original, which tells that the catalog is behind."""
    monkeypatch.setattr(ImageChangeHandler, "on_any_event", lambda self, event: None)
    source = art_root / "Plain.bmp"
    make_image(source, (10, 20, 200))
    os.utime(source, (1_000_000_000, 1_000_000_000))
    with client_factory() as client:
        items = client.get("/api/art").json()["items"]
        item = next(item for item in items if item["relative_path"] == "Plain.bmp")
        make_image(source, (200, 20, 10))
        os.utime(source, (1_000_000_000, 1_000_000_000))
        response = client.get(item["thumbnail_url"])
        with Image.open(BytesIO(response.content)) as image:
            red_value, _, blue_value = image.convert("RGB").getpixel((0, 0))
        assert red_value > blue_value
        assert not any(item["sha256"] in path.name for path in cache_files(settings))

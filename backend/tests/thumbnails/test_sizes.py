"""The small thumbnails, beside the large ones that were there first."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from artwall.thumbnails import store as thumbnails
from artwall.thumbnails.store import ThumbnailStore
from support.client import rescan
from support.files import cache_files


def hang_large(client: TestClient, art_root: Path) -> dict[str, Any]:
    """Add a picture that is larger than both sizes, and return its artwork."""
    Image.new("RGB", (2000, 1000), (20, 100, 180)).save(art_root / "Large.png")
    return next(
        item for item in rescan(client)["items"] if item["relative_path"] == "Large.png"
    )


def small_url(item: dict[str, Any]) -> str:
    return f"{item['thumbnail_url']}&size=small"


def size_of(content: bytes) -> tuple[int, int]:
    with Image.open(BytesIO(content)) as image:
        image.load()
        assert image.format == "WEBP"
        return image.size


def names(settings: Settings) -> list[str]:
    return [path.name for path in cache_files(settings)]


@pytest.fixture
def renders(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Note the longest edge of everything that is rendered."""
    original_render = thumbnails.render_webp
    edges: list[int] = []

    def noting(opened: Image.Image, max_edge: int) -> bytes:
        edges.append(max_edge)
        return original_render(opened, max_edge)

    monkeypatch.setattr(thumbnails, "render_webp", noting)
    return edges


def test_an_address_without_a_size_is_the_large_one(
    client: TestClient, art_root: Path
) -> None:
    item = hang_large(client, art_root)
    default = client.get(item["thumbnail_url"])
    large = client.get(f"{item['thumbnail_url']}&size=large")
    small = client.get(small_url(item))

    assert size_of(default.content) == (1280, 640)
    assert large.content == default.content
    assert small.headers["content-type"] == "image/webp"
    assert small.headers["cache-control"] == "no-cache"
    assert size_of(small.content) == (640, 320)


@pytest.mark.parametrize("size", ["", "640", "Small", "huge", "../small"])
def test_an_unknown_size_is_refused(
    client: TestClient, settings: Settings, size: str
) -> None:
    """It neither makes a thumbnail nor falls back to one."""
    item = client.get("/api/art").json()["items"][0]
    answer = client.get(item["thumbnail_url"], params={"id": item["id"], "size": size})
    assert answer.status_code == 422
    assert cache_files(settings) == []


def test_a_small_one_is_made_from_the_large_one_on_disk(
    client: TestClient,
    art_root: Path,
    settings: Settings,
    renders: list[int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The original is not rendered again, and the large file stays as it was."""
    item = hang_large(client, art_root)
    client.get(item["thumbnail_url"])
    [large] = cache_files(settings)
    before = (large.read_bytes(), large.stat().st_mtime_ns)
    renders.clear()

    def no_rendering(*_: object) -> bytes:
        raise AssertionError("The original was rendered again")

    monkeypatch.setattr(ThumbnailStore, "_render", no_rendering)
    first = client.get(small_url(item))
    again = client.get(small_url(item))

    assert size_of(first.content) == (640, 320)
    assert again.content == first.content
    assert renders == [640]
    assert (large.read_bytes(), large.stat().st_mtime_ns) == before
    assert names(settings) == [
        f"v1-1280-q80-{item['sha256']}.webp",
        f"v1-640-q80-{item['sha256']}.webp",
    ]


def test_a_small_one_leaves_the_large_one_ready(
    client: TestClient, art_root: Path, settings: Settings, renders: list[int]
) -> None:
    """The artwork's page asks for it next, and the original is read only once."""
    item = hang_large(client, art_root)
    assert size_of(client.get(small_url(item)).content) == (640, 320)
    assert renders == [1280, 640]
    assert len(names(settings)) == 2

    assert size_of(client.get(item["thumbnail_url"]).content) == (1280, 640)
    assert renders == [1280, 640]


def test_a_picture_that_is_small_already_is_stored_once(
    client: TestClient, settings: Settings
) -> None:
    item = client.get("/api/art").json()["items"][0]
    small = client.get(small_url(item))
    assert size_of(small.content) == (32, 24)
    assert client.get(item["thumbnail_url"]).content == small.content
    assert names(settings) == [f"v1-1280-q80-{item['sha256']}.webp"]


@pytest.mark.parametrize("damaged", ["v1-640-", "v1-1280-", "v1-"])
def test_damaged_files_are_made_again(
    client: TestClient, art_root: Path, settings: Settings, damaged: str
) -> None:
    """A damaged large one costs the small one nothing but time."""
    item = hang_large(client, art_root)
    fresh = client.get(small_url(item)).content
    for path in cache_files(settings):
        if path.name.startswith(damaged):
            path.write_bytes(b"not a webp")
        elif damaged == "v1-1280-":
            path.unlink()

    assert client.get(small_url(item)).content == fresh
    assert size_of(client.get(item["thumbnail_url"]).content) == (1280, 640)
    for path in cache_files(settings):
        size_of(path.read_bytes())


def test_both_sizes_follow_a_changed_file(client: TestClient, art_root: Path) -> None:
    """Without a rescan, and also when only the large one of the old file is there."""
    item = hang_large(client, art_root)
    client.get(item["thumbnail_url"])
    Image.new("RGB", (1000, 2000), (200, 10, 20)).save(art_root / "Large.png")
    assert size_of(client.get(small_url(item)).content) == (320, 640)


def test_a_missing_file_has_no_small_one_either(
    client: TestClient, art_root: Path
) -> None:
    item = hang_large(client, art_root)
    assert client.get(small_url(item)).status_code == 200
    (art_root / "Large.png").unlink()
    assert client.get(small_url(item)).status_code == 404

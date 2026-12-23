"""The bounds and the cleanup of the thumbnails on disk."""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from artwall.thumbnails import files as thumbnail_files
from artwall.thumbnails.store import ThumbnailStore
from support.client import ClientFactory, rescan
from support.files import cache_files, file_snapshot, hang_pictures, thumbnail_folder

# A file that a crash left behind. Every cleanup removes it, which shows that one ran.
UNFINISHED = ".unfinished.webp"


def wait_until(condition: Callable[[], bool]) -> None:
    """Wait for the cleanup, which runs in the background."""
    deadline = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < deadline, "Cleanup did not finish"
        time.sleep(0.02)


def many(client: TestClient) -> list[dict[str, Any]]:
    """Return the added pictures in their order on the wall."""
    items = client.get("/api/art", params={"folder": "Many"}).json()["items"]
    assert items
    return items


def entry_for(settings: Settings, item: dict[str, Any]) -> Path | None:
    """Return the stored thumbnail of an artwork."""
    matches = [path for path in cache_files(settings) if item["sha256"] in path.name]
    assert len(matches) <= 1
    return matches[0] if matches else None


def test_startup_removes_unreferenced_and_unfinished_files(
    client_factory: ClientFactory, settings: Settings
) -> None:
    """Thumbnails that no artwork uses and leftovers of a crash leave the disk."""
    with client_factory() as client:
        item = client.get("/api/art").json()["items"][0]
        fresh = client.get(item["thumbnail_url"]).content

    folder = thumbnail_folder(settings)
    kept = cache_files(settings)
    unreferenced = kept[0].name.replace(item["sha256"], "a" * 64)
    (folder / unreferenced).write_bytes(b"of a removed artwork")
    (folder / f".{kept[0].name}").write_bytes(b"unfinished")
    (folder / "notes.txt").write_text("not a thumbnail", encoding="utf-8")

    with client_factory() as client:
        wait_until(lambda: cache_files(settings) == kept)
        assert client.get(item["thumbnail_url"]).content == fresh
    assert (folder / "notes.txt").exists()


def test_rescan_removes_only_thumbnails_without_artwork(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """A duplicate keeps the shared thumbnail; the last one to go removes it."""
    items = {item["title"]: item for item in client.get("/api/art").json()["items"]}
    for item in items.values():
        assert client.get(item["thumbnail_url"]).status_code == 200
    shared = entry_for(settings, items["Dawn"])
    other = entry_for(settings, items["Blue Ray"])
    assert shared is not None and other is not None

    (art_root / items["Sunset One"]["relative_path"]).unlink()
    (thumbnail_folder(settings) / UNFINISHED).write_bytes(b"marks the cleanup")
    client.post("/api/rescan")
    wait_until(lambda: len(cache_files(settings)) == 2)
    assert shared.exists()

    (art_root / items["Dawn"]["relative_path"]).unlink()
    client.post("/api/rescan")
    wait_until(lambda: cache_files(settings) == [other])


def test_cleanup_knows_both_sizes(
    client_factory: ClientFactory, art_root: Path, settings: Settings
) -> None:
    """Both stay as long as their artwork does, and both go with it."""
    Image.new("RGB", (2000, 1000), (20, 100, 180)).save(art_root / "Large.png")
    with client_factory() as client:
        item = next(
            item
            for item in rescan(client)["items"]
            if item["relative_path"] == "Large.png"
        )
        client.get(f"{item['thumbnail_url']}&size=small")
    kept = cache_files(settings)
    assert len(kept) == 2
    for path in kept:
        obsolete = path.name.replace(item["sha256"], "a" * 64)
        path.with_name(obsolete).write_bytes(b"of a removed artwork")

    with client_factory() as client:
        wait_until(lambda: cache_files(settings) == kept)
        (art_root / "Large.png").unlink()
        client.post("/api/rescan")
        wait_until(lambda: cache_files(settings) == [])


def test_empty_catalog_keeps_thumbnails(
    client_factory: ClientFactory, art_root: Path, settings: Settings
) -> None:
    """A new catalog without any art must not cost every thumbnail."""
    with client_factory() as client:
        items = client.get("/api/art").json()["items"]
        assert client.get(items[0]["thumbnail_url"]).status_code == 200
    stored = cache_files(settings)

    (art_root / "Albums").rename(art_root.with_name("elsewhere"))
    (settings.data_dir / "catalog.sqlite3").unlink()
    (thumbnail_folder(settings) / UNFINISHED).write_bytes(b"marks the cleanup")
    with client_factory() as client:
        assert rescan(client)["total"] == 0
        wait_until(lambda: cache_files(settings) == stored)


@pytest.mark.parametrize("bound", ["entries", "bytes"])
def test_full_store_drops_the_least_recently_used(
    client_factory: ClientFactory,
    art_root: Path,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    bound: str,
) -> None:
    """The caps hold after every request, and every picture is still served."""
    hang_pictures(art_root, 12)
    with client_factory() as client:
        works = many(client)
        first = client.get(works[0]["thumbnail_url"]).content
        # Plain pictures of one size, so this is room for about four of them.
        max_bytes = int(len(first) * 4.5)
        if bound == "entries":
            monkeypatch.setattr(thumbnail_files, "MAX_ENTRIES", 4)
        else:
            monkeypatch.setattr(thumbnail_files, "MAX_BYTES", max_bytes)

        def within_caps() -> bool:
            sizes = []
            for path in cache_files(settings):
                with suppress(FileNotFoundError):  # Cleanup may be running.
                    sizes.append(path.stat().st_size)
            return len(sizes) <= 4 and sum(sizes) <= max_bytes

        for work in works[1:]:
            stored = client.get(work["thumbnail_url"])
            assert stored.status_code == 200
            assert within_caps()
            # Showing the first picture again keeps it among the recent ones.
            assert client.get(works[0]["thumbnail_url"]).content == first
            if entry_for(settings, work) is None:
                wait_until(lambda: len(cache_files(settings)) < 4)
                client.get(work["thumbnail_url"])
                assert entry_for(settings, work) is not None

        assert entry_for(settings, works[0]) is not None
        assert entry_for(settings, works[1]) is None
        assert client.get(works[1]["thumbnail_url"]).status_code == 200


def test_caps_apply_to_files_that_were_already_there(
    client_factory: ClientFactory,
    art_root: Path,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Files are counted from the disk, so a restart or a crash loses no count."""
    hang_pictures(art_root, 8)
    with client_factory() as client:
        for work in many(client):
            client.get(work["thumbnail_url"])
    assert len(cache_files(settings)) == 8

    monkeypatch.setattr(thumbnail_files, "MAX_ENTRIES", 5)
    with client_factory():
        wait_until(lambda: len(cache_files(settings)) <= 5)


def test_files_deleted_by_hand_make_room_again(
    client: TestClient,
    art_root: Path,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A store emptied by hand fills again instead of staying full."""
    hang_pictures(art_root, 8)
    client.post("/api/rescan")
    monkeypatch.setattr(thumbnail_files, "MAX_ENTRIES", 4)
    works = many(client)
    for work in works[:4]:
        client.get(work["thumbnail_url"])
    for path in cache_files(settings):
        path.unlink()

    def stores_again() -> bool:
        assert client.get(works[4]["thumbnail_url"]).status_code == 200
        return entry_for(settings, works[4]) is not None

    wait_until(stores_again)


def test_cleanup_leaves_a_thumbnail_that_is_in_use(
    client: TestClient,
    art_root: Path,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cleanup passes over an entry being served and finishes the rest."""
    item = next(
        item
        for item in client.get("/api/art").json()["items"]
        if item["title"] == "Blue Ray"
    )
    assert client.get(item["thumbnail_url"]).status_code == 200
    entry = entry_for(settings, item)
    assert entry is not None
    unfinished = thumbnail_folder(settings) / UNFINISHED
    original_open = Image.open

    def clean_while_reading(source: Any, *args: Any, **kwargs: Any) -> Image.Image:
        monkeypatch.setattr(Image, "open", original_open)
        unfinished.write_bytes(b"marks the cleanup")
        (art_root / item["relative_path"]).rename(art_root / "gone.txt")
        assert client.post("/api/rescan").status_code == 200
        wait_until(lambda: not unfinished.exists())
        assert entry.exists()
        (art_root / "gone.txt").rename(art_root / item["relative_path"])
        return original_open(source, *args, **kwargs)

    monkeypatch.setattr(Image, "open", clean_while_reading)
    assert client.get(item["thumbnail_url"]).status_code == 200


def test_unwritable_store_still_serves_thumbnails(
    client: TestClient, settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    """A full, broken, or read-only disk costs speed, not pictures. The log says so
    once, not for every picture."""
    folder = thumbnail_folder(settings)
    folder.parent.mkdir()
    folder.write_text("in the way", encoding="utf-8")
    for item in client.get("/api/art").json()["items"]:
        assert client.get(item["thumbnail_url"]).status_code == 200
    assert caplog.text.count("Thumbnails cannot be stored") == 1


def test_thumbnails_only_add_their_own_folder_to_the_art_root(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    """The user's files stay as they are, and thumbnails do not become artwork."""
    before = file_snapshot(art_root)
    for item in client.get("/api/art").json()["items"]:
        assert client.get(item["thumbnail_url"]).status_code == 200
    stored = {path.relative_to(art_root).as_posix() for path in cache_files(settings)}
    assert stored

    after = file_snapshot(art_root)
    assert {path: after[path] for path in before} == before
    assert after.keys() - before.keys() == stored
    assert rescan(client)["total"] == 3


def test_storing_a_thumbnail_never_creates_the_art_root(tmp_path: Path) -> None:
    """A folder in place of a drive that is gone would look like an empty library."""
    store = ThumbnailStore(tmp_path / "gone", set, lambda record: False)
    store.files.start()
    try:
        wait_until(lambda: store.files._counted)
        store.files.save("a" * 64, b"thumbnail")
    finally:
        store.files.close()
    assert not (tmp_path / "gone").exists()

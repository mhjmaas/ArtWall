"""Which files a scan reads, and which it takes from the catalog."""

from __future__ import annotations

import hashlib
import os
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.art_root import scanner
from artwall.core.config import Settings
from support.client import wait_for_art, wait_for_initial_scan
from support.copies import copy_to
from support.edit_requests import SUNSET
from support.files import make_image

ALBUMS = ["Blue-Ray.png", "Dawn.jpg", "Sunset_One.jpg"]


def make_old(folder: Path) -> None:
    """Give all files a time long before any scan."""
    long_ago = time.time() - 100_000
    for path in folder.rglob("*"):
        if path.is_file():
            os.utime(path, (long_ago, long_ago))


def change_unseen(path: Path) -> None:
    """Change the content, but neither the size nor the modified time."""
    before = path.stat()
    content = path.read_bytes()
    path.write_bytes(content[:-1] + bytes([content[-1] ^ 0xFF]))
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


def content_hash(path: Path) -> str:
    """Return the hash of what a file holds now."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hash_of(client: TestClient, name: str) -> str:
    """Return the cataloged hash of an artwork, found by its file name."""
    items: list[dict[str, Any]] = client.get("/api/art").json()["items"]
    return next(
        str(item["sha256"]) for item in items if item["relative_path"].endswith(name)
    )


@pytest.fixture
def read(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Collect the names of the files that scans read."""
    names: list[str] = []
    file_sha256 = scanner.file_sha256

    def note(path: Path) -> str:
        names.append(path.name)
        return file_sha256(path)

    monkeypatch.setattr(scanner, "file_sha256", note)
    return names


@pytest.fixture
def old_art(settings: Settings, art_root: Path, read: list[str]) -> Iterator[None]:
    """Have a catalog of files that were not changed for long."""
    make_old(art_root)
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
    assert sorted(read) == ALBUMS
    read.clear()
    yield


@pytest.mark.usefixtures("old_art")
def test_automatic_scans_read_only_new_files(
    settings: Settings, art_root: Path, read: list[str]
) -> None:
    """The startup scan and one for new art keep what is known of the rest."""
    with TestClient(create_app(settings)) as client:
        before = client.get("/api/art").json()["items"]
        wait_for_initial_scan(client)
        assert read == []
        assert client.get("/api/art").json()["items"] == before

        make_image(art_root / "New.png", (1, 2, 3))
        after = wait_for_art(client, lambda page: page["total"] == 4)["items"]
        assert set(read) == {"New.png"}
        assert [item for item in after if item["relative_path"] != "New.png"] == before


def test_every_copy_is_known_by_itself(
    settings: Settings, art_root: Path, read: list[str]
) -> None:
    """A scan reads a copy that is new or changed, and none of the others."""
    copy_to(art_root, SUNSET, "Zoo/Evening.jpg", "Zoo/Sea.jpg")
    make_old(art_root)
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
    assert sorted(read) == sorted([*ALBUMS, "Evening.jpg", "Sea.jpg"])
    read.clear()

    changed = art_root / "Zoo" / "Sea.jpg"
    change_unseen(changed)
    os.utime(changed)
    copy_to(art_root, SUNSET, "Zoo/Another.jpg")
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        assert sorted(read) == ["Another.jpg", "Sea.jpg"]
        assert client.get("/api/art").json()["total"] == 4


@pytest.mark.usefixtures("old_art")
def test_file_with_another_time_is_read(
    settings: Settings, art_root: Path, read: list[str]
) -> None:
    """A changed file is found at startup, and only that one is read."""
    changed = art_root / "Albums" / "Dawn.jpg"
    change_unseen(changed)
    os.utime(changed)
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        assert read == ["Dawn.jpg"]
        assert hash_of(client, "Dawn.jpg") == content_hash(changed)


def test_files_changed_shortly_before_a_scan_are_read_again(
    settings: Settings, art_root: Path, read: list[str]
) -> None:
    """They may have changed once more within the same step of their time."""
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
    changed = art_root / "Albums" / "Dawn.jpg"
    change_unseen(changed)
    read.clear()
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        assert sorted(read) == ALBUMS
        assert hash_of(client, "Dawn.jpg") == content_hash(changed)


@pytest.mark.usefixtures("old_art")
def test_rescan_art_reads_everything(
    settings: Settings, art_root: Path, read: list[str]
) -> None:
    """What automatic scans cannot see is found when the user asks."""
    change_unseen(art_root / "Albums" / "Dawn.jpg")
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        before = hash_of(client, "Dawn.jpg")
        read.clear()
        assert client.post("/api/rescan").status_code == 200
        assert sorted(read) == ALBUMS
        assert hash_of(client, "Dawn.jpg") != before


@pytest.mark.usefixtures("old_art")
def test_reported_file_is_read_though_it_looks_the_same(
    settings: Settings, art_root: Path
) -> None:
    """The watcher saw it being written to."""
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        before = hash_of(client, "Dawn.jpg")
        change_unseen(art_root / "Albums" / "Dawn.jpg")
        deadline = time.monotonic() + 5
        while hash_of(client, "Dawn.jpg") == before:
            assert time.monotonic() < deadline, "The change was not cataloged"
            time.sleep(0.05)


@pytest.mark.usefixtures("old_art")
def test_rescan_art_during_an_automatic_scan_still_reads_everything(
    settings: Settings, read: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scan that goes on is followed by a complete one, before the answer."""
    app = create_app(settings)
    manager = app.state.scan_manager
    started, release = threading.Event(), threading.Event()
    scan = manager.scanner

    def scan_when_released() -> object:
        records = scan()
        started.set()
        assert release.wait(5)
        return records

    monkeypatch.setattr(manager, "scanner", scan_when_released)
    with TestClient(app):
        try:
            assert started.wait(5)
            assert read == []
            execution = manager.request_execution("manual")
        finally:
            release.set()
        assert manager.wait_for_execution(execution, 5)["status"] == "completed"
        assert sorted(read) == ALBUMS

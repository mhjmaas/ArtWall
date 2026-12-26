"""Adding a picture while a scan reads or publishes, and what follows it."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.adding.writing import FileBeingAdded
from artwall.app import create_app
from artwall.core.config import Settings
from artwall.scanning.lifecycle import ScanManager
from support.client import rescan, wait_for_initial_scan, wait_for_scan_status
from support.files import make_image
from support.pictures_to_add import marks, picture, put_in_new, saved, sent


class Scan:
    """A scan that stops after it read the art, until it may go on."""

    def __init__(self, manager: ScanManager) -> None:
        self._scanner = manager.scanner
        self.read, self.go_on = threading.Event(), threading.Event()
        self.times = 0
        self.hold = False
        manager.scanner = self._scan

    def _scan(self) -> Any:
        self.times += 1
        records = self._scanner()
        if self.hold:
            self.hold = False
            self.read.set()
            assert self.go_on.wait(10)
        return records


@pytest.fixture
def scan(settings: Settings) -> Iterator[tuple[TestClient, Scan]]:
    app = create_app(settings)
    held = Scan(app.state.scan_manager)
    with TestClient(app) as client:
        wait_for_initial_scan(client)
        held.times = 0
        yield client, held
        held.go_on.set()


def paths(client: TestClient) -> set[str]:
    items = client.get("/api/art").json()["items"]
    return {one["relative_path"] for one in items}


def test_a_scan_that_goes_on_takes_the_new_work_along(
    scan: tuple[TestClient, Scan], settings: Settings
) -> None:
    client, held = scan
    before = paths(client)
    held.hold = True
    with ThreadPoolExecutor() as together:
        scanning = together.submit(rescan, client)
        assert held.read.wait(5)
        work = saved(client, sent(client, picture())["id"])["artwork"]
        # The watcher tells of the new file.
        client.app.state.scan_manager.note_change(  # type: ignore[attr-defined]
            settings.art_root / "Albums" / "Harbor.jpg"
        )
        held.go_on.set()
        scanning.result(10)
    assert paths(client) == before | {"Albums/Harbor.jpg"}
    assert client.get(f"/api/art/{work['id']}").json() == work
    status = client.get("/api/scan/status").json()
    assert (status["count"], status["missing"]) == (len(before) + 1, 0)
    assert held.times == 1


def test_a_scan_that_goes_on_leaves_the_mark_of_a_new_folder(
    scan: tuple[TestClient, Scan],
) -> None:
    client, held = scan
    held.hold = True
    with ThreadPoolExecutor() as together:
        scanning = together.submit(rescan, client)
        assert held.read.wait(5)
        work = put_in_new(
            client, sent(client, picture())["id"], "Albums", "Klee", holds="art"
        )
        held.go_on.set()
        scanning.result(10)
    for _ in range(2):
        assert marks(client)["Albums/Klee"] == "art"
        assert client.get(f"/api/art/{work['id']}").json()["kind"] == "art"
        rescan(client)


def test_other_art_that_arrives_still_starts_it_over(
    scan: tuple[TestClient, Scan], settings: Settings
) -> None:
    client, held = scan
    held.hold = True
    with ThreadPoolExecutor() as together:
        scanning = together.submit(rescan, client)
        assert held.read.wait(5)
        saved(client, sent(client, picture())["id"])
        make_image(settings.art_root / "Albums" / "New.png", (7, 7, 7))
        client.app.state.scan_manager.note_change(  # type: ignore[attr-defined]
            settings.art_root / "Albums" / "New.png"
        )
        held.go_on.set()
        scanning.result(10)
    assert {"Albums/Harbor.jpg", "Albums/New.png"} <= paths(client)


@pytest.mark.parametrize("busy", ["publish", "start over", "remove missing"])
def test_adding_waits_for_who_changes_the_whole_catalog(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch, busy: str
) -> None:
    app: Any = client.app
    catalog, manager = app.state.catalog, app.state.scan_manager
    begun, go_on = threading.Event(), threading.Event()
    name = {
        "publish": "replace_all",
        "start over": "start_over",
        "remove missing": "remove_missing",
    }[busy]
    if busy == "remove missing":
        (settings.art_root / "Albums" / "Dawn.jpg").unlink()
        rescan(client)
    original = getattr(catalog, name)

    def slow(*given: Any) -> None:
        begun.set()
        assert go_on.wait(10)
        original(*given)

    monkeypatch.setattr(catalog, name, slow)
    id = sent(client, picture())["id"]
    with ThreadPoolExecutor() as together:
        if busy == "publish":
            first = together.submit(rescan, client)
        elif busy == "start over":
            first = together.submit(manager.start_over, catalog.start_over)
        else:
            missing = "/api/scan/missing?works=1&copies=0"
            first = together.submit(client.delete, missing)
        assert begun.wait(5)
        adding = together.submit(saved, client, id)
        # A short while, to see that it does not go on.
        time.sleep(0.2)
        assert not adding.done()
        go_on.set()
        first.result(10)
        work = adding.result(10)["artwork"]
    wait_for_scan_status(client, lambda one: one["status"] == "completed")
    rescan(client)
    assert "Albums/Harbor.jpg" in paths(client)
    assert client.get(f"/api/art/{work['id']}").json()["kind"] == "art"


@pytest.mark.parametrize("folder", ["", "Albums", "new"])
def test_no_scan_starts_because_of_an_added_file(
    scan: tuple[TestClient, Scan], folder: str
) -> None:
    client, held = scan
    # The watcher may still tell of what was there before it started.
    time.sleep(0.5)
    held.times = 0
    before = client.get("/api/scan/status").json()
    for name in ("One.jpg", "Two.jpg"):
        id = sent(client, picture(), name)["id"]
        if folder == "new":
            put_in_new(client, id, "", name.removesuffix(".jpg"), holds="art")
        else:
            saved(client, id, folder)
    # Longer than changes gather and pause in tests.
    time.sleep(1)
    after = client.get("/api/scan/status").json()
    assert held.times == 0
    assert after["committed_at"] == before["committed_at"]
    assert after["scan_id"] == before["scan_id"]
    assert after["changing"] is False


def test_a_look_at_the_listing_finds_nothing_new(client: TestClient) -> None:
    manager = client.app.state.scan_manager  # type: ignore[attr-defined]
    before = client.get("/api/scan/status").json()["scan_id"]
    saved(client, sent(client, picture())["id"])
    manager._listing_check.run()
    time.sleep(1)
    assert client.get("/api/scan/status").json()["scan_id"] == before


def test_a_picture_is_added_after_a_scan_that_failed(
    scan: tuple[TestClient, Scan],
) -> None:
    client, _ = scan
    manager = client.app.state.scan_manager  # type: ignore[attr-defined]
    good = manager.scanner

    def fail() -> Any:
        raise OSError("The drive is slow")

    manager.scanner = fail
    assert client.post("/api/rescan").status_code == 400
    saved(client, sent(client, picture())["id"])
    assert "Albums/Harbor.jpg" in paths(client)
    manager.scanner = good
    rescan(client)
    assert "Albums/Harbor.jpg" in paths(client)


def test_a_scan_that_ends_while_the_file_gets_its_name_goes_on(
    scan: tuple[TestClient, Scan],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file is there already, and its work not yet."""
    client, held = scan
    named, commit = threading.Event(), threading.Event()
    give_name = FileBeingAdded.give_name

    def slow(self: FileBeingAdded, name: str) -> Any:
        file = give_name(self, name)
        client.app.state.scan_manager.note_change(  # type: ignore[attr-defined]
            settings.art_root / "Albums" / name
        )
        named.set()
        assert commit.wait(10)
        return file

    monkeypatch.setattr(FileBeingAdded, "give_name", slow)
    id = sent(client, picture())["id"]
    held.hold = True
    with ThreadPoolExecutor() as together:
        scanning = together.submit(rescan, client)
        assert held.read.wait(5)
        adding = together.submit(saved, client, id)
        assert named.wait(5)
        held.go_on.set()
        # A short while, for the scan to get as far as it can.
        time.sleep(0.2)
        commit.set()
        adding.result(10)
        scanning.result(10)
    assert held.times == 1
    assert "Albums/Harbor.jpg" in paths(client)

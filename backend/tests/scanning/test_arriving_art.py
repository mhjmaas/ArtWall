"""Art that takes a while to arrive in the art root, as when it is copied."""

from __future__ import annotations

import json
import os
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.art_root import unfinished
from artwall.art_root.watcher import ImageChangeHandler
from artwall.core.config import Settings
from artwall.scanning import changes
from support.client import (
    rescan,
    wait_for_art,
    wait_for_initial_scan,
    wait_for_scan_status,
)
from support.files import make_detailed_jpeg, make_image

PICTURE = make_detailed_jpeg()
HALF = PICTURE[: len(PICTURE) // 2]


def status_of(client: TestClient) -> dict[str, Any]:
    status: dict[str, Any] = client.get("/api/scan/status").json()
    return status


def paths(page: dict[str, Any]) -> set[str]:
    return {item["relative_path"] for item in page["items"]}


def test_a_slow_copy_leads_to_one_scan_that_is_announced(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The status tells of the changes at once, and until they are on the wall."""
    monkeypatch.setattr(changes, "QUIET_SECONDS", 2.0)
    before = status_of(client)
    assert before["changing"] is False

    make_image(art_root / "1.png", (1, 2, 1))
    wait_for_scan_status(client, lambda status: status["changing"], timeout=1.9)
    for number in range(2, 6):
        time.sleep(0.4)  # Copying pauses, for longer than changes gather.
        make_image(art_root / f"{number}.png", (1, 2, number))
        status = status_of(client)
        assert (status["changing"], status["scan_id"]) == (True, before["scan_id"])

    after = wait_for_scan_status(client, lambda status: not status["changing"])
    assert after["scan_id"] == before["scan_id"] + 1
    assert after["count"] == 8


def test_what_is_the_same_is_not_announced(client: TestClient, art_root: Path) -> None:
    """An event about a file that is as the catalog knows it is no change."""
    client.app.state.scan_manager.note_change(art_root / "Albums" / "Dawn.jpg")
    deadline = time.monotonic() + 1  # Shows that nothing happens.
    while time.monotonic() < deadline:
        assert status_of(client)["changing"] is False
        time.sleep(0.02)


def test_a_sidecar_that_follows_its_picture_is_read(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sidecars that arrive make the scan wait for the next one."""
    monkeypatch.setattr(changes, "QUIET_SECONDS", 2.0)
    make_image(art_root / "New.png", (1, 2, 3))
    time.sleep(1.2)  # Twice this is longer than the quiet time.
    (art_root / "Other.json").write_text("{}", encoding="utf-8")
    time.sleep(1.2)
    sidecar = json.dumps({"title": "The Wave"})
    (art_root / "New.json").write_text(sidecar, encoding="utf-8")

    page = wait_for_art(client, lambda page: page["total"] == 4)
    assert "The Wave" in {item["title"] for item in page["items"]}


def test_rescan_art_does_not_wait_for_a_pause(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(changes, "QUIET_SECONDS", 60)
    make_image(art_root / "New.png", (1, 2, 3))
    wait_for_scan_status(client, lambda status: status["changing"])

    assert rescan(client)["total"] == 4
    wait_for_scan_status(client, lambda status: not status["changing"])


def test_half_a_file_is_left_out_until_all_of_it_is_there(
    client: TestClient, art_root: Path
) -> None:
    """Also by Rescan art, and the catalog is stale until then."""
    (art_root / "New.jpg").write_bytes(HALF)
    make_image(art_root / "Whole.png", (1, 2, 3))
    page = rescan(client)
    assert page["total"] == 4
    assert "New.jpg" not in paths(page)
    assert status_of(client)["stale"] is True

    (art_root / "New.jpg").write_bytes(PICTURE)
    wait_for_art(client, lambda page: "New.jpg" in paths(page))
    wait_for_scan_status(client, lambda status: not status["stale"])


def test_half_a_file_leads_to_one_scan(client: TestClient, art_root: Path) -> None:
    """Nothing scans again and again while a copy is stalled."""
    before = status_of(client)
    (art_root / "New.jpg").write_bytes(HALF)
    wait_for_scan_status(
        client, lambda status: status["scan_id"] == before["scan_id"] + 1
    )
    time.sleep(2.5)  # Shows that nothing happens while it is looked at twice.
    after = status_of(client)
    assert after["scan_id"] == before["scan_id"] + 1
    assert after["changing"] is False


def test_art_stays_as_it_was_while_its_file_is_written_over(
    client: TestClient, art_root: Path
) -> None:
    before = client.get("/api/art").json()["items"]
    (art_root / "Albums" / "Dawn.jpg").write_bytes(HALF)
    assert rescan(client)["items"] == before
    assert status_of(client)["missing"] == 0

    (art_root / "Albums" / "Dawn.jpg").write_bytes(PICTURE)
    page = wait_for_art(client, lambda page: page["items"] != before)
    assert page["total"] == 3


def test_a_file_that_stays_damaged_hangs_in_the_end(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (art_root / "New.jpg").write_bytes(HALF)
    assert rescan(client)["total"] == 3
    monkeypatch.setattr(unfinished, "GIVE_UP_AFTER_SECONDS", 0)
    wait_for_art(client, lambda page: page["total"] == 4)
    wait_for_scan_status(client, lambda status: not status["stale"])


def test_a_hidden_file_does_not_make_a_scan_wait(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Other programs keep their own notes in the art root."""
    monkeypatch.setattr(changes, "QUIET_SECONDS", 1.0)
    make_image(art_root / "New.png", (1, 2, 3))
    write_until_art_hangs(client, art_root / ".state.json")


def test_changes_that_never_pause_are_scanned_in_the_end(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(changes, "QUIET_SECONDS", 60)
    monkeypatch.setattr(changes, "LONGEST_WAIT_SECONDS", 1)
    make_image(art_root / "New.png", (1, 2, 3))
    write_until_art_hangs(client, art_root / "state.json")


def write_until_art_hangs(client: TestClient, path: Path) -> None:
    """Write a file again and again, more slowly than changes gather."""
    deadline = time.monotonic() + 8
    while client.get("/api/art").json()["total"] == 3:
        assert time.monotonic() < deadline, "The new art was not cataloged"
        path.write_text("{}", encoding="utf-8")
        time.sleep(0.4)


def test_new_art_at_the_path_of_a_renamed_work_is_new(
    client: TestClient, art_root: Path
) -> None:
    """Also when a scan finds only half of it there."""
    dawn, renamed = art_root / "Albums" / "Dawn.jpg", art_root / "Albums" / "Old.jpg"
    before = client.get("/api/art").json()["items"]
    dawn_id = next(one["id"] for one in before if one["title"] == "Dawn")
    dawn.rename(renamed)
    dawn.write_bytes(HALF)
    assert rescan(client)["total"] == 3

    dawn.write_bytes(PICTURE)
    items = rescan(client)["items"]
    ids = {item["relative_path"]: item["id"] for item in items}
    assert len(items) == 4
    assert ids["Albums/Old.jpg"] == dawn_id


@pytest.mark.skipif(os.geteuid() == 0, reason="Root may open every file")
def test_a_file_that_cannot_be_opened_yet_does_not_stop_the_scan(
    client: TestClient, art_root: Path
) -> None:
    locked, known = art_root / "Locked.png", art_root / "Albums" / "Dawn.jpg"
    make_image(locked, (1, 2, 3))
    make_image(art_root / "New.png", (3, 2, 1))
    locked.chmod(0)
    known.chmod(0)
    page = rescan(client)
    assert "New.png" in paths(page)
    assert "Albums/Dawn.jpg" in paths(page)
    assert "Locked.png" not in paths(page)

    known.chmod(0o644)
    locked.chmod(0o644)
    wait_for_art(client, lambda page: "Locked.png" in paths(page))


def test_a_copy_without_events_leads_to_one_scan(
    settings: Settings, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a network share, listing the files tells when they stop changing."""
    monkeypatch.setattr(ImageChangeHandler, "on_any_event", lambda self, event: None)
    monkeypatch.setattr(changes, "QUIET_SECONDS", 1.0)
    with TestClient(create_app(replace(settings, art_check_seconds=0.1))) as client:
        wait_for_initial_scan(client)
        time.sleep(1.5)  # Starting to watch asks for one comparison too.
        before = status_of(client)
        for number in range(6):
            (art_root / f"{number}.jpg").write_bytes(HALF)
            time.sleep(0.2)
            (art_root / f"{number}.jpg").write_bytes(PICTURE + bytes([number]))
            time.sleep(0.2)
        after = wait_for_scan_status(client, lambda status: status["count"] == 9)
        assert after["scan_id"] == before["scan_id"] + 1

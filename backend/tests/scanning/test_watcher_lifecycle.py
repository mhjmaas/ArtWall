"""Watcher supervision and recovery tests."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from watchdog.observers.api import BaseObserver

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.scanning import lifecycle as scan_lifecycle
from support.client import (
    ClientFactory,
    wait_for_art,
    wait_for_initial_scan,
    wait_for_scan_status,
)
from support.files import make_image


def break_watching(monkeypatch: pytest.MonkeyPatch) -> threading.Event:
    """Let no observer start, as when Linux runs out of watches, until it is set."""
    repaired = threading.Event()
    start = BaseObserver.start

    def fail_to_start(self: BaseObserver) -> None:
        if not repaired.is_set():
            raise OSError("inotify watch limit reached")
        start(self)

    monkeypatch.setattr(BaseObserver, "start", fail_to_start)
    return repaired


def test_changes_while_nothing_watched_are_found(
    settings: Settings, art_root: Path
) -> None:
    """An observer that stopped is replaced, and what it missed is cataloged."""
    app = create_app(settings)
    with TestClient(app) as client:
        wait_for_initial_scan(client)
        app.state.scan_manager._watcher._stop_observer()
        make_image(art_root / "Missed.png", (10, 20, 30))
        wait_for_art(client, lambda page: page["total"] == 4)
        make_image(art_root / "Seen.png", (10, 20, 31))
        wait_for_art(client, lambda page: page["total"] == 5)


def test_art_root_that_moves_away_for_a_moment_is_watched_again(
    client: TestClient, art_root: Path
) -> None:
    """The observer ends with the move, though the same folder is back at once."""
    wait_for_scan_status(client, lambda status: status["status"] == "completed")
    time.sleep(0.5)
    art_root.rename(art_root.with_name("away"))
    art_root.with_name("away").rename(art_root)
    time.sleep(2.5)
    make_image(art_root / "Later.png", (10, 20, 30))
    wait_for_art(client, lambda page: page["total"] == 4)


def test_catalog_is_stale_while_nothing_watches(
    client_factory: ClientFactory, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scans still work, and the warning goes once watching does too."""
    repaired = break_watching(monkeypatch)
    with client_factory() as client:
        status = client.get("/api/scan/status").json()
        assert status["watch_error"] == "inotify watch limit reached"
        assert status["stale"] is True
        assert status["count"] == 3

        make_image(art_root / "Added.png", (10, 20, 30))
        answer = client.post("/api/rescan").json()
        assert answer["count"] == 4
        assert answer["stale"] is True

        # The warning outlives the error until a scan has what was missed.
        sidecar = art_root / "Missed.json"
        os.mkfifo(sidecar)
        make_image(art_root / "Missed.png", (10, 20, 31))
        repaired.set()
        status = wait_for_scan_status(
            client, lambda status: status["watch_error"] is None
        )
        assert status["stale"] is True
        assert status["count"] == 4
        sidecar.write_text("{}", encoding="utf-8")
        status = wait_for_scan_status(client, lambda status: not status["stale"])
        assert status["count"] == 5


def test_last_commit_outlives_a_restart_and_a_failed_scan(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    """A start without the art root still tells when the catalog was checked."""
    started = time.time()
    with client_factory() as client:
        before = client.get("/api/scan/status").json()
        assert started <= before["committed_at"] <= time.time()
        assert before["stale"] is False

    away = art_root.with_name("away")
    art_root.rename(away)
    with TestClient(create_app(settings)) as client:
        status = wait_for_scan_status(
            client, lambda status: status["status"] == "failed"
        )
        assert status["committed_at"] == before["committed_at"]
        assert status["count"] == 3
        assert status["stale"] is True
        assert client.get("/api/art").json()["total"] == 3

        away.rename(art_root)
        status = wait_for_scan_status(client, lambda status: not status["stale"])
        assert status["status"] == "completed"
        assert status["committed_at"] > before["committed_at"]


def test_changes_make_the_catalog_stale_until_a_scan_has_them(
    client: TestClient, art_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only what stays uncataloged is worth a warning, which a new scan keeps."""
    monkeypatch.setattr(scan_lifecycle, "STALE_AFTER_SECONDS", 0.5)
    # A scan waits for someone to write to the sidecar of new artwork.
    sidecar = art_root / "Slow.json"
    os.mkfifo(sidecar)
    make_image(art_root / "Slow.png", (1, 2, 3))
    status = wait_for_scan_status(
        client, lambda status: status["stale"] and status["status"] == "scanning"
    )
    assert status["count"] == 3

    # This scan has missed the next change, so another one follows.
    make_image(art_root / "Second.png", (4, 5, 6))
    time.sleep(0.5)
    sidecar.write_text("{}", encoding="utf-8")
    time.sleep(0.5)
    status = client.get("/api/scan/status").json()
    assert status["stale"] is True
    assert status["count"] == 3
    sidecar.write_text("{}", encoding="utf-8")
    status = wait_for_scan_status(client, lambda status: not status["stale"])
    assert status["count"] == 5


def test_quick_automatic_scans_never_warn(
    client: TestClient, art_root: Path
) -> None:
    """The catalog follows a change soon enough to say nothing about it."""
    make_image(art_root / "Quick.png", (1, 2, 3))
    seen = []
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        status = client.get("/api/scan/status").json()
        seen.append(status["stale"])
        if status["count"] == 4:
            break
        time.sleep(0.02)
    else:
        raise AssertionError("The change was not cataloged")
    assert not any(seen)

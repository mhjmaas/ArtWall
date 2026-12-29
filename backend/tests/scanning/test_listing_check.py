"""Changes that give no filesystem event, as on a network share."""

from __future__ import annotations

import errno
import os
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.art_root import scanner
from artwall.art_root.known_files import KnownFiles
from artwall.art_root.scanner import find_images
from artwall.art_root.watcher import ImageChangeHandler
from artwall.core.config import Settings
from artwall.scanning.listing_check import ListingCheck
from support.client import wait_for_art, wait_for_initial_scan, wait_for_scan_status
from support.copies import copy_to
from support.edit_requests import SUNSET
from support.files import make_image


@pytest.fixture
def share(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Run Artwall where no event arrives, looking for changes often."""
    monkeypatch.setattr(ImageChangeHandler, "on_any_event", lambda self, event: None)
    app = create_app(replace(settings, art_check_seconds=0.1))
    with TestClient(app) as client:
        wait_for_initial_scan(client)
        # Starting to watch asks for one comparison too, within a second.
        time.sleep(1.5)
        yield client


def test_changes_without_events_reach_the_wall(
    share: TestClient, art_root: Path
) -> None:
    """New, changed, and deleted art is found."""
    make_image(art_root / "Quiet.png", (10, 20, 30))
    page = wait_for_art(share, lambda page: page["total"] == 4)
    before = {item["relative_path"]: item["sha256"] for item in page["items"]}

    make_image(art_root / "Quiet.png", (200, 20, 30))
    wait_for_art(
        share,
        lambda page: all(
            item["sha256"] != before["Quiet.png"] for item in page["items"]
        ),
    )

    (art_root / "Quiet.png").unlink()
    wait_for_art(share, lambda page: page["total"] == 3)


def test_every_copy_is_compared(share: TestClient, art_root: Path) -> None:
    """Also those in folders where their artwork does not hang."""
    copy_to(art_root, SUNSET, "Zoo/Evening.jpg", "Zoo/Sea.jpg")
    wait_for_art(share, lambda page: page["snapshot"] > 1)
    assert share.get("/api/art", params={"folder": "Zoo"}).json()["total"] == 1

    make_image(art_root / "Zoo" / "Sea.jpg", (200, 20, 30))
    wait_for_art(share, lambda page: page["total"] == 4)

    (art_root / "Zoo" / "Evening.jpg").unlink()
    wait_for_scan_status(share, lambda status: status["missing_copies"] == 1)


def test_unchanged_files_ask_for_no_scan(share: TestClient, art_root: Path) -> None:
    """Checks go on without a scan, also when only a sidecar changes."""
    before = share.get("/api/scan/status").json()
    (art_root / "Albums" / "Dawn.json").write_text("{}", encoding="utf-8")
    time.sleep(1)  # Shows that nothing happens during several checks.
    assert share.get("/api/scan/status").json() == before


def test_share_that_fails_for_a_moment_loses_no_art(
    share: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scan fails and keeps the catalog, and recovers with the share."""
    before = share.get("/api/art").json()
    walk = os.walk

    def fail_to_list(folder, onerror):
        onerror(OSError(errno.EIO, "Input/output error", str(folder)))
        return iter(())

    monkeypatch.setattr(scanner.os, "walk", fail_to_list)
    status = wait_for_scan_status(share, lambda status: status["status"] == "failed")
    # The words of the system are for the log.
    assert status["error"] == {"code": "scan-failed", "values": {}}
    assert share.get("/api/art").json() == before

    monkeypatch.setattr(scanner.os, "walk", walk)
    wait_for_scan_status(share, lambda status: not status["stale"])
    assert share.get("/api/art").json()["items"] == before["items"]


def test_failing_scan_is_not_repeated_until_the_files_change(art_root: Path) -> None:
    """Each scan reads the whole library, so the same files are tried once."""
    asked: list[bool] = []
    check = ListingCheck(
        art_root, lambda: KnownFiles([]), lambda: True, lambda: asked.append(True)
    )
    check.run()
    check.run()
    assert len(asked) == 1

    make_image(art_root / "New.png", (1, 2, 3))
    check.run()
    assert len(asked) == 2


def test_failed_scan_of_known_files_is_tried_once_more(art_root: Path) -> None:
    """A scan that failed by accident is made up for without a change."""
    known = KnownFiles((file, "") for file in find_images(art_root, art_root))
    asked: list[bool] = []
    behind = True
    check = ListingCheck(
        art_root, lambda: known, lambda: behind, lambda: asked.append(True)
    )
    check.run()
    check.run()
    assert len(asked) == 1

    behind = False
    check.run()
    assert len(asked) == 1
    behind = True
    check.run()
    assert len(asked) == 2

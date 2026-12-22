"""Concurrency tests for the background scan lifecycle."""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

from artwall.art_root.scanner import scan_art_root
from artwall.catalog.store import Catalog
from artwall.core.config import Settings
from artwall.scanning.lifecycle import ScanManager
from support.files import make_image


def test_overlapping_requests_share_one_execution(tmp_path: Path) -> None:
    """A second request coalesces with the active background execution."""
    root = tmp_path / "art"
    root.mkdir()
    settings = Settings(art_root=root, data_dir=tmp_path / "data")
    started = threading.Event()
    release = threading.Event()

    def scanner():
        started.set()
        assert release.wait(2)
        return []

    manager = ScanManager(settings, Catalog(settings.data_dir), scanner=scanner)
    try:
        manager.start()
        assert started.wait(1)
        execution = manager.request_execution("manual")
        assert manager.request_execution("manual") is execution
        release.set()
        assert manager.wait_for_execution(execution, 2)["status"] == "completed"
    finally:
        release.set()
        manager.close()


def test_mid_scan_change_retries_same_execution(tmp_path: Path) -> None:
    """A revision during scanning causes one retry without losing the waiter."""
    root = tmp_path / "art"
    make_image(root / "Original.png", (10, 20, 30))
    settings = Settings(art_root=root, data_dir=tmp_path / "data")
    started = threading.Event()
    release = threading.Event()
    calls = 0
    manager: ScanManager

    def scanner():
        nonlocal calls
        calls += 1
        records = scan_art_root(root)
        if calls == 1:
            started.set()
            assert release.wait(2)
            make_image(root / "Added.png", (40, 50, 60))
            manager.note_change(root / "Added.png")
        return records

    manager = ScanManager(settings, Catalog(settings.data_dir), scanner=scanner)
    try:
        manager.start()
        assert started.wait(1)
        execution = manager.request_execution("manual")
        release.set()
        payload = manager.wait_for_execution(execution, 5)
        assert payload["status"] == "completed"
        assert calls >= 2
        assert manager.catalog.snapshot_page(10, 0).total == 2
    finally:
        release.set()
        manager.close()


def test_a_scan_under_way_starts_again_when_the_catalog_is_emptied(
    tmp_path: Path,
) -> None:
    """What it took from the old catalog never gets into the new one."""
    root = tmp_path / "art"
    make_image(root / "Original.png", (10, 20, 30))
    settings = Settings(art_root=root, data_dir=tmp_path / "data")
    catalog = Catalog(settings.data_dir)
    catalog.replace_all([replace(one, title="Old") for one in scan_art_root(root)])
    started = threading.Event()
    release = threading.Event()
    calls = 0

    def scanner():
        nonlocal calls
        calls += 1
        if calls == 1:
            stored = [replace(one, title="Old") for one in scan_art_root(root)]
            started.set()
            assert release.wait(2)
            return stored
        return scan_art_root(root)

    manager = ScanManager(settings, catalog, scanner=scanner)
    try:
        manager.start()
        assert started.wait(1)
        manager.start_over(catalog.start_over)
        assert manager.status()["committed_at"] is None
        execution = manager.request_execution("manual")
        release.set()
        assert manager.wait_for_execution(execution, 5)["status"] == "completed"
        assert calls == 2
        (record,) = catalog.snapshot_page(10, 0).records
        assert record.title == "Original"
    finally:
        release.set()
        manager.close()

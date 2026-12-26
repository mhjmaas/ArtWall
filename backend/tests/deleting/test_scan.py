"""Scan coordination for artwork deletion."""

from __future__ import annotations

import hashlib
import threading
import time

import pytest

from artwall.art_root.scanner import scan_art_root
from artwall.catalog.files.removing import CatalogRemover
from artwall.core.config import Settings
from artwall.deleting.service import ArtworkDeleter, DeleteExpectation
from artwall.scanning.lifecycle import ScanManager
from support.deleting import catalog_with_records


def test_a_scan_that_read_the_work_before_delete_cannot_restore_it(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    started = threading.Event()
    release = threading.Event()
    calls = 0

    def scanner() -> list[object]:
        nonlocal calls
        calls += 1
        found = scan_art_root(settings.art_root)
        if calls == 1:
            started.set()
            assert release.wait(5)
        return found

    manager = ScanManager(settings, catalog, scanner=scanner)
    deleter = ArtworkDeleter(settings.art_root, settings.data_dir, catalog, manager)
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg",),
    )
    try:
        manager.start()
        assert started.wait(2)
        before = manager.status()
        deleter.delete(record.id, expected)
        status = manager.status()
        assert status["count"] == 2
        assert status["snapshot"] > before["snapshot"]
        release.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if calls >= 2 and manager.status()["status"] == "completed":
                break
            time.sleep(0.01)
        assert calls >= 2
        assert catalog.get(record.id) is None
        assert not image.exists()
    finally:
        release.set()
        manager.close()


def test_a_failed_delete_attempt_still_invalidates_an_older_scan(
    settings: Settings,
) -> None:
    catalog, _ = catalog_with_records(settings)
    started = threading.Event()
    release = threading.Event()
    second_call = threading.Event()
    calls = 0

    def scanner() -> list[object]:
        nonlocal calls
        calls += 1
        found = scan_art_root(settings.art_root)
        if calls == 1:
            started.set()
            assert release.wait(5)
        elif calls == 2:
            second_call.set()
        return found

    def fail() -> None:
        raise RuntimeError("cleanup failed")

    manager = ScanManager(settings, catalog, scanner=scanner)
    try:
        manager.start()
        assert started.wait(2)
        with pytest.raises(RuntimeError, match="cleanup failed"):
            manager.delete_artwork(fail)
        release.set()
        assert second_call.wait(2)
    finally:
        release.set()
        manager.close()


def test_failed_delete_refreshes_status_after_the_catalog_commit(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    manager = ScanManager(settings, catalog)
    try:
        manager.start()
        deadline = time.monotonic() + 5
        while manager.status()["status"] != "completed":
            assert time.monotonic() < deadline
            time.sleep(0.01)
        before = manager.status()
        expected_hash = hashlib.sha256(image.read_bytes()).hexdigest()

        def fail_after_commit() -> None:
            CatalogRemover(settings.data_dir).delete(
                record.id,
                sha256=expected_hash,
                places=("Albums/Sunset_One.jpg",),
                operation_id="failed-delete",
            )
            raise RuntimeError("cleanup failed")

        with pytest.raises(RuntimeError, match="cleanup failed"):
            manager.delete_artwork(fail_after_commit)
        status = manager.status()
        assert status["count"] == 2
        assert status["snapshot"] > before["snapshot"]
    finally:
        manager.close()

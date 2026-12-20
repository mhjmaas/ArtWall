"""Concurrency and snapshot consistency tests for the scan API."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.art_root.scanner import scan_art_root
from artwall.artworks.record import make_artwork_id
from artwall.core.config import Settings
from support.client import wait_for_art as wait_for_snapshot
from support.files import make_image


def test_mid_scan_change_never_publishes_a_partial_snapshot(
    tmp_path: Path,
) -> None:
    """A revision during a scan retries without exposing a partial catalog."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    make_image(art_root / "Original.png", (10, 20, 30))
    settings = Settings(art_root=art_root, data_dir=tmp_path / "data")
    app = create_app(settings)
    block_armed = threading.Event()
    second_started = threading.Event()
    release_second = threading.Event()

    def controlled_scanner():
        records = scan_art_root(art_root)
        if block_armed.is_set():
            block_armed.clear()
            second_started.set()
            assert release_second.wait(5)
        return records

    app.state.scan_manager.scanner = controlled_scanner
    try:
        with TestClient(app) as client:
            wait_for_snapshot(client, lambda payload: payload["total"] == 1)
            block_armed.set()
            app.state.scan_manager.request_execution("manual")
            assert second_started.wait(2)

            old_snapshot = client.get("/api/art").json()
            assert {
                item["relative_path"] for item in old_snapshot["items"]
            } == {"Original.png"}

            make_image(art_root / "Added.png", (40, 50, 60))
            app.state.scan_manager.note_change(art_root / "Added.png")
            release_second.set()

            allowed_snapshots = [
                {"Original.png"},
                {"Original.png", "Added.png"},
            ]
            payload: dict[str, Any] = {}
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                payload = client.get("/api/art").json()
                paths = {item["relative_path"] for item in payload["items"]}
                assert paths in allowed_snapshots, payload
                if paths == allowed_snapshots[1]:
                    break
                time.sleep(0.05)
            else:
                raise AssertionError(f"Follow-up snapshot was not published: {payload}")
    finally:
        release_second.set()


def test_overlapping_http_rescans_share_one_execution(tmp_path: Path) -> None:
    """Concurrent manual requests coalesce instead of running concurrent scans."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    settings = Settings(art_root=art_root, data_dir=tmp_path / "data")
    app = create_app(settings)
    manager = app.state.scan_manager
    request_execution = manager.request_execution
    manual_requests = threading.Barrier(3)

    def synchronized_request(trigger: str):
        execution = request_execution(trigger)
        if trigger == "manual":
            manual_requests.wait(timeout=2)
        return execution

    manager.request_execution = synchronized_request
    started = threading.Event()
    release = threading.Event()
    calls = 0

    def controlled_scanner():
        nonlocal calls
        calls += 1
        if calls == 1:
            started.set()
            assert release.wait(5)
        return scan_art_root(art_root)

    app.state.scan_manager.scanner = controlled_scanner
    try:
        with TestClient(app) as client:
            assert started.wait(2)
            with ThreadPoolExecutor(max_workers=2) as executor:
                requests = [
                    executor.submit(client.post, "/api/rescan") for _ in range(2)
                ]
                manual_requests.wait(timeout=2)
                release.set()
                responses = [request.result(timeout=5) for request in requests]

            assert all(response.status_code == 200 for response in responses)
            assert len({response.json()["scan_id"] for response in responses}) == 1
            assert calls == 1
    finally:
        release.set()


def test_catalog_publication_is_atomic_during_concurrent_reads(
    tmp_path: Path,
) -> None:
    """Readers see complete old or new snapshots during a large commit."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    make_image(art_root / "Original.png", (10, 20, 30))
    settings = Settings(art_root=art_root, data_dir=tmp_path / "data")
    app = create_app(settings)
    release_scan = threading.Event()
    try:
        with TestClient(app) as client:
            wait_for_snapshot(client, lambda payload: payload["total"] == 1)
            base_record = scan_art_root(art_root)[0]
            records = [
                replace(
                    base_record,
                    id=make_artwork_id(
                        f"{index:064x}", f"New/Piece_{index:04d}.png"
                    ),
                    sha256=f"{index:064x}",
                    relative_path=f"New/Piece_{index:04d}.png",
                    title=f"Piece {index}",
                )
                for index in range(5000)
            ]
            block_armed = threading.Event()
            scan_started = threading.Event()

            def controlled_scanner():
                if block_armed.is_set():
                    block_armed.clear()
                    scan_started.set()
                    assert release_scan.wait(5)
                return records

            app.state.scan_manager.scanner = controlled_scanner
            block_armed.set()
            with ThreadPoolExecutor(max_workers=1) as executor:
                request = executor.submit(client.post, "/api/rescan")
                assert scan_started.wait(2)
                release_scan.set()
                while not request.done():
                    payload = client.get(
                        "/api/art", params={"limit": 1}
                    ).json()
                    assert payload["total"] in {1, len(records)}, payload
                    if payload["total"] == 1:
                        assert payload["items"][0]["relative_path"] == "Original.png"
                    else:
                        assert payload["items"][0]["relative_path"].startswith("New/")
                response = request.result(timeout=5)
            assert response.status_code == 200
            assert response.json()["count"] == len(records)
    finally:
        release_scan.set()


def test_art_page_reads_one_catalog_snapshot(tmp_path: Path) -> None:
    """A commit between COUNT and rows cannot mix catalog snapshots."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    make_image(art_root / "Original.png", (10, 20, 30))
    settings = Settings(art_root=art_root, data_dir=tmp_path / "data")
    app = create_app(settings)
    with TestClient(app) as client:
        wait_for_snapshot(client, lambda payload: payload["total"] == 1)
        catalog = app.state.catalog
        base_record = scan_art_root(art_root)[0]
        with catalog.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")

        original_connect = catalog.connect
        pause_count = threading.Event()
        count_read = threading.Event()
        allow_rows = threading.Event()
        replace_done = threading.Event()

        @contextmanager
        def controlled_connect():
            with original_connect() as connection:
                if pause_count.is_set():
                    count_seen = False

                    def trace(sql: str) -> None:
                        nonlocal count_seen
                        if "SELECT COUNT(*)" in sql:
                            count_seen = True
                        elif count_seen and "SELECT" in sql:
                            pause_count.clear()
                            count_read.set()
                            assert allow_rows.wait(5)
                            count_seen = False

                    connection.set_trace_callback(trace)
                yield connection

        catalog.connect = controlled_connect
        new_records = [
            replace(
                base_record,
                id=make_artwork_id(
                    f"{index + 1:064x}", f"New/New_{index}.png"
                ),
                sha256=f"{index + 1:064x}",
                relative_path=f"New/New_{index}.png",
                title=f"New {index}",
            )
            for index in range(2)
        ]
        pause_count.set()
        writer: threading.Thread | None = None
        with ThreadPoolExecutor(max_workers=1) as executor:
            try:
                request = executor.submit(
                    client.get, "/api/art", params={"limit": 10}
                )
                assert count_read.wait(2)

                def replace_catalog() -> None:
                    catalog.replace_all(new_records)
                    replace_done.set()

                writer = threading.Thread(target=replace_catalog)
                writer.start()
                assert replace_done.wait(2)
                allow_rows.set()
                response = request.result(timeout=5)
            finally:
                allow_rows.set()
                if writer is not None:
                    writer.join(timeout=2)

        assert response.status_code == 200
        payload = response.json()
        assert payload["total"] == 1
        assert {item["relative_path"] for item in payload["items"]} == {
            "Original.png"
        }

"""Browser coverage for scan recovery and non-blocking progress."""

from __future__ import annotations

import threading
from pathlib import Path

from conftest import make_image, running_server
from playwright.sync_api import Browser, Route


def test_browser_initial_scan_failure_allows_manual_retry(
    browser: Browser, tmp_path: Path
) -> None:
    """A failed first scan leaves a recoverable error without partial artwork."""
    art_root = tmp_path / "missing-art"
    with running_server(art_root, tmp_path / "scan-first-run-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")

        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent === 'Scan failed'"
        )
        assert page.locator(".art-card").count() == 0
        assert page.locator("#wall-error").is_visible()
        assert not page.locator("#empty-state").is_visible()
        assert page.locator("#rescan").is_enabled()

        art_root.mkdir()
        make_image(art_root / "Recovered.png", (10, 20, 30))
        page.locator("#rescan").click()

        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 1 && "
            "document.querySelector('#scan-status')?.textContent.includes('Scan complete')"
        )
        assert not page.locator("#wall-error").is_visible()

        make_image(art_root / "Automatic.png", (40, 50, 60))
        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 2"
        )


def test_browser_scan_progress_keeps_loaded_wall_available(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Scan progress does not replace or blank the last committed wall."""

    held_routes: list[Route] = []
    request_held = threading.Event()

    def hold_rescan(route: Route) -> None:
        held_routes.append(route)
        request_held.set()

    with running_server(
        art_root, tmp_path / "scan-progress-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 3"
        )
        page.route("**/api/rescan", hold_rescan)

        try:
            page.locator("#rescan").click()
            assert request_held.wait(2)
            page.wait_for_function(
                "() => document.querySelector('#scan-status')?.textContent.includes('Scanning')"
            )
            assert page.locator(".art-card").count() == 3
            assert page.locator("#wall").get_attribute("aria-busy") == "true"
        finally:
            for route in held_routes:
                route.continue_()

        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent.includes('Scan complete')"
        )
        assert page.locator(".art-card").count() == 3


def test_browser_failed_rescan_keeps_last_good_wall_and_retries(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A failed rescan preserves the wall and can be retried after recovery."""
    with running_server(
        art_root, tmp_path / "scan-failure-retention-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 3"
        )

        missing_root = art_root.with_name("missing-art")
        art_root.rename(missing_root)
        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent === 'Scan failed'"
        )
        assert page.locator(".art-card").count() == 3
        assert page.locator("#wall-error").is_visible()
        assert page.locator("#rescan").is_enabled()

        missing_root.rename(art_root)
        make_image(art_root / "Recovered.png", (40, 50, 60))
        page.locator("#rescan").click()
        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 4 && "
            "document.querySelector('#scan-status')?.textContent.includes('Scan complete')"
        )
        assert not page.locator("#wall-error").is_visible()

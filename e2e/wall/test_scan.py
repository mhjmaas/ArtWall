"""Browser coverage for scan recovery and non-blocking progress."""

from __future__ import annotations

import threading
from pathlib import Path

from playwright.sync_api import Browser, Route, expect

from pages.wall import wait_for_titles, wall_notice
from pages.wall_menu import open_menu, rescan_button, rescan_from_menu
from support.files import make_image
from support.scan_events import FAKE_SCAN_EVENTS
from support.server import running_server
from support.told import told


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
        wait_for_titles(page, [])
        message = page.get_by_role("alert")
        assert "Your art could not be scanned" in message.inner_text()
        assert page.get_by_text("This wall is still empty").count() == 0

        art_root.mkdir()
        make_image(art_root / "Recovered.png", (10, 20, 30))
        message.get_by_role("button", name="Rescan art").click()

        wait_for_titles(page, ["Recovered"])
        assert message.count() == 0

        make_image(art_root / "Automatic.png", (40, 50, 60))
        wait_for_titles(page, ["Automatic", "Recovered"])


def test_browser_scan_progress_keeps_loaded_wall_available(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Scan progress does not replace or blank the last committed wall."""

    held_routes: list[Route] = []
    request_held = threading.Event()

    def hold_rescan(route: Route) -> None:
        held_routes.append(route)
        request_held.set()

    with running_server(art_root, tmp_path / "scan-progress-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        page.route("**/api/rescan", hold_rescan)

        try:
            rescan_from_menu(page)
            assert request_held.wait(2)
            page.wait_for_function(
                "() => document.querySelector('#scan-status')?.textContent.includes('Scanning')"
            )
            wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
            assert page.locator(".wall-notice").inner_text() == "Scanning art root…"
            assert page.locator("#wall").get_attribute("aria-busy") == "true"
        finally:
            for route in held_routes:
                route.continue_()

        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent.includes('Scan complete')"
        )
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])


def test_changes_are_told_until_they_are_on_the_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The words stay the same while art arrives and while it is scanned."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page()
        page.add_init_script(FAKE_SCAN_EVENTS)
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        notice = wall_notice(page)

        page.evaluate("tell({ changing: true })")
        expect(notice).to_contain_text("Changes found in your art folder")
        rescan = open_menu(page).get_by_role("button", name="Rescan art")
        expect(rescan).to_have_attribute("aria-disabled", "false")

        page.evaluate("tell({ changing: true, status: 'scanning', scanned: 2 })")
        expect(notice).to_contain_text("Changes found in your art folder")

        page.evaluate("tell({})")
        expect(notice).to_have_count(0)


def test_rescan_is_an_icon_until_it_is_needed_and_keeps_the_focus(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """An arrow, a ring while a scan runs, and a word once the wall may be behind."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page()
        page.add_init_script(FAKE_SCAN_EVENTS)
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        panel = open_menu(page)
        rescan = rescan_button(page)
        page.evaluate("tell({})")
        expect(rescan).to_have_text("")
        expect(rescan).to_have_attribute("title", "Rescan art")
        rescan.focus()

        page.evaluate("tell({ status: 'scanning' })")
        expect(panel).to_contain_text("Looking through your art folder")
        expect(rescan).to_have_attribute("aria-disabled", "true")
        expect(rescan).to_be_focused()

        failed = {"status": "failed", "error": told("no-art-found")}
        for status, words in (
            ({"stale": True}, "may not be on the wall yet"),
            ({"stale": True, "watch_error": "x"}, "cannot notice changes"),
            (failed, "No art was found in your art folder"),
        ):
            page.evaluate("(status) => tell(status)", status)
            expect(panel).to_contain_text(words)
            expect(rescan).to_have_text("Rescan")
            expect(rescan).to_be_focused()

        page.evaluate("tell({ changing: true })")
        expect(panel).to_contain_text("Changes found in your art folder")
        expect(rescan).to_have_text("")
        page.evaluate("loseConnection()")
        expect(panel).to_contain_text("Artwall cannot be reached")
        expect(rescan).to_be_disabled()
        expect(rescan).to_be_focused()


def test_an_empty_wall_tells_that_art_is_arriving(
    browser: Browser, tmp_path: Path
) -> None:
    (tmp_path / "art").mkdir()
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page()
        page.add_init_script(FAKE_SCAN_EVENTS)
        page.goto(base_url, wait_until="domcontentloaded")
        page.get_by_text("This wall is still empty").wait_for()

        page.evaluate("tell({ changing: true })")
        expect(page.get_by_role("heading", name="Your art is arriving")).to_be_visible()


def test_browser_failed_rescan_keeps_last_good_wall_and_retries(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A failed rescan preserves the wall and can be retried after recovery."""
    with running_server(art_root, tmp_path / "scan-failure-retention-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])

        missing_root = art_root.with_name("missing-art")
        art_root.rename(missing_root)
        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent === 'Scan failed'"
        )
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        retry = page.get_by_role("alert").get_by_role("button", name="Rescan art")
        assert retry.is_visible()

        missing_root.rename(art_root)
        make_image(art_root / "Recovered.png", (40, 50, 60))
        retry.click()
        wait_for_titles(page, ["Recovered", "Dawn", "Sunset One", "Blue Ray"])
        page.get_by_role("alert").wait_for(state="detached")

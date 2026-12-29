"""Browser coverage for the menu at the end of the ledge."""

from __future__ import annotations

import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import curator_link, menu, menu_button, open_menu, rescan_button
from support.files import make_image
from support.folder_walls import DESKTOP, LANDSCAPE_PHONE, PHONE, SMALL_PHONE, TABLET
from support.scan_events import FAKE_SCAN_EVENTS
from support.server import running_server
from support.told import told


@contextmanager
def open_wall(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    screen: dict[str, int] = DESKTOP,
    script: str = "",
) -> Iterator[Page]:
    """Open the wall of a fresh server."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=screen, reduced_motion="reduce"
        )
        page.add_init_script(script)
        page.goto("/", wait_until="domcontentloaded")
        yield page


@pytest.mark.parametrize("way", ["Escape", "button", "outside"])
def test_menu_closes_and_gives_the_focus_back(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    """Every way to close the menu ends at its button, and does nothing else."""
    with open_wall(browser, art_root, tmp_path) as page:
        wait_for_artwork(page)
        expect(menu_button(page)).to_have_attribute("aria-expanded", "false")
        box = artwork_link(page, "Sunset One").bounding_box()
        assert box is not None
        open_menu(page)
        expect(menu_button(page)).to_have_attribute("aria-expanded", "true")
        expect(menu(page)).to_be_focused()

        if way == "Escape":
            page.keyboard.press("Escape")
        elif way == "button":
            menu_button(page).click()
        else:
            page.mouse.click(box["x"] + 20, box["y"] + 20)
        expect(menu(page)).to_have_count(0)
        expect(menu_button(page)).to_be_focused()
        assert page.url.endswith("/")


def test_menu_works_with_the_keyboard(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Tab goes through the menu and on to the wall, which closes it."""
    with open_wall(browser, art_root, tmp_path) as page:
        wait_for_artwork(page)
        menu_button(page).focus()
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        expect(menu(page).get_by_role("radio", name="Folder")).to_be_focused()
        page.keyboard.press("Tab")
        expect(menu(page).get_by_role("radio", name="Auto")).to_be_focused()
        page.keyboard.press("ArrowLeft")
        expect(menu(page).get_by_role("radio", name="Dark")).to_be_checked()
        page.keyboard.press("Tab")
        expect(curator_link(page)).to_be_focused()
        page.keyboard.press("Tab")
        expect(rescan_button(page)).to_be_focused()
        page.keyboard.press("Enter")
        expect(rescan_button(page)).to_be_focused()
        page.keyboard.press("Tab")
        settings = menu(page).get_by_role("link", name="Settings")
        expect(settings).to_be_focused()
        expect(settings).to_have_accessible_description(
            "Folders, sources, Frames and model"
        )
        page.keyboard.press("Tab")
        expect(menu(page)).to_have_count(0)
        expect(menu_button(page)).not_to_be_focused()


@pytest.mark.parametrize("dark", [False, True])
def test_the_button_is_filled_while_the_menu_is_open(
    browser: Browser, art_root: Path, tmp_path: Path, dark: bool
) -> None:
    """Also under the pointer that pressed it."""
    with open_wall(browser, art_root, tmp_path) as page:
        page.emulate_media(color_scheme="dark" if dark else "light")
        wait_for_artwork(page)
        open_menu(page)
        ink = "rgb(241, 244, 241)" if dark else "rgb(22, 28, 26)"
        assert menu_button(page).evaluate("button => button.matches(':hover')")
        expect(menu_button(page)).to_have_css("background-color", ink)
        menu_button(page).click()
        expect(menu_button(page)).not_to_have_css("background-color", ink)


def test_a_control_on_the_ledge_closes_the_menu_and_works(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Going on to the filters needs one press."""
    with open_wall(browser, art_root, tmp_path) as page:
        wait_for_artwork(page)
        open_menu(page)
        page.get_by_role("button", name="Filters").click()
        page.get_by_role("tab", name="Collections").wait_for()
        expect(menu(page)).to_have_count(0)
        assert page.get_by_role("button", name="Rescan art").count() == 0


@pytest.mark.parametrize(
    "screen", [DESKTOP, TABLET, PHONE, SMALL_PHONE, LANDSCAPE_PHONE]
)
def test_menu_is_reachable_and_fits_every_screen(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """The ledge holds the button, and the panel stays inside the window."""
    with open_wall(browser, art_root, tmp_path, screen) as page:
        wait_for_artwork(page)
        controls = [
            page.get_by_role("searchbox", name="Search artwork"),
            page.get_by_role("button", name="Filters"),
            menu_button(page),
        ]
        boxes = [control.bounding_box() for control in controls]
        edges = [(box["x"], box["x"] + box["width"]) for box in boxes if box]
        assert len(edges) == 3
        assert edges[0][1] <= edges[1][0] and edges[1][1] <= edges[2][0]
        assert edges[2][1] <= screen["width"]

        panel = open_menu(page).bounding_box()
        assert panel is not None
        assert panel["x"] >= 0 and panel["y"] >= 0
        assert panel["x"] + panel["width"] <= screen["width"]
        assert panel["y"] + panel["height"] <= screen["height"] - 72
        assert menu(page).evaluate("menu => menu.scrollHeight <= menu.clientHeight")
        page.get_by_role("radio", name="Dark").check()
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]


def test_catalog_status_tells_size_age_and_progress(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The menu words the last commit, a running scan, and a failed one."""
    with open_wall(browser, art_root, tmp_path, script=FAKE_SCAN_EVENTS) as page:
        wait_for_artwork(page)
        panel = open_menu(page)
        rescan = rescan_button(page)
        for seconds, words in [
            (5, "just now"),
            (12 * 60 + 5, "12 minutes ago"),
            (3600 + 5, "1 hour ago"),
            (25 * 3600, "yesterday"),
            (-600, "just now"),
        ]:
            last = {"committed_at": time.time() - seconds, "count": 80214}
            page.evaluate("(status) => tell(status)", last)
            expect(panel).to_contain_text("80,214 works")
            expect(panel).to_contain_text(f"Checked {words}")

        running = {**last, "status": "scanning", "scanned": 1240}
        page.evaluate("(status) => tell(status)", running)
        expect(panel).to_contain_text("1,240 works so far")
        expect(panel).to_contain_text("80,214 works")
        expect(rescan).to_be_disabled()

        failed = {**last, "status": "failed", "error": told("no-art-found")}
        page.evaluate("(status) => tell(status)", failed)
        expect(panel).to_contain_text("No art was found in your art folder")
        with page.expect_response("**/api/rescan"):
            rescan.click()
        expect(panel).not_to_contain_text("No art was found in your art folder")


def test_first_scan_shows_its_progress_on_the_wall(
    browser: Browser, tmp_path: Path
) -> None:
    """An empty wall says how far the first scan is."""
    (tmp_path / "art").mkdir()
    with open_wall(
        browser, tmp_path / "art", tmp_path, script=FAKE_SCAN_EVENTS
    ) as page:
        page.get_by_text("This wall is still empty").wait_for()
        page.evaluate("tell({ status: 'scanning', scanned: 1240 })")
        page.get_by_role("heading", name="Hanging your art").wait_for()
        page.locator("#wall").get_by_text("1,240 works so far").wait_for()


def test_lost_connection_is_not_a_failed_scan(browser: Browser, tmp_path: Path) -> None:
    """An empty wall says that Artwall is out of reach, until it is back."""
    (tmp_path / "art").mkdir()
    with open_wall(browser, tmp_path / "art", tmp_path) as page:
        page.get_by_text("This wall is still empty").wait_for()
    # The server is gone now.
    alert = page.get_by_role("alert")
    alert.get_by_role("heading", name="Artwall cannot be reached").wait_for()
    assert page.get_by_text("could not be scanned").count() == 0
    alert.get_by_role("button", name="Try again").wait_for()


def test_wall_comes_back_with_the_connection(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Artwork stays while Artwall is out of reach, and a failed load is repeated."""
    with open_wall(browser, art_root, tmp_path, script=FAKE_SCAN_EVENTS) as page:
        wait_for_artwork(page)
        page.evaluate("loseConnection()")
        notice = page.locator(".wall-notice")
        expect(notice).to_contain_text("Artwall cannot be reached")
        assert artwork_link(page, "Sunset One").is_visible()

        page.route("**/api/art?*", lambda route: route.abort())
        with page.expect_event("requestfailed"):
            page.get_by_role("searchbox", name="Search artwork").fill("Sunset")
        page.keyboard.press("Escape")
        page.get_by_role("heading", name="Artwall cannot be reached").wait_for()
        page.unroute("**/api/art?*")
        page.evaluate("tell({})")
        artwork_link(page, "Sunset One").wait_for()
        expect(page.get_by_text(re.compile("cannot be reached"))).to_have_count(0)


def test_filters_do_not_hide_a_failed_scan(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A wall where nothing matches still shows a scan and what went wrong."""
    with open_wall(browser, art_root, tmp_path, script=FAKE_SCAN_EVENTS) as page:
        wait_for_artwork(page)
        page.get_by_role("searchbox", name="Search artwork").fill("zzzz")
        page.keyboard.press("Escape")
        page.get_by_role("heading", name="Nothing here matches").wait_for()
        notice = page.locator(".wall-notice")
        page.evaluate("tell({ status: 'scanning' })")
        expect(notice).to_contain_text("Scanning art root")
        failed = {"status": "failed", "error": told("no-art-found")}
        page.evaluate("(status) => tell(status)", failed)
        expect(notice).to_contain_text("No art was found in your art folder")


def test_unanswered_rescan_is_not_a_failed_scan(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Without an answer nothing is known about the scan, and the wall says so."""
    with open_wall(browser, art_root, tmp_path, script=FAKE_SCAN_EVENTS) as page:
        wait_for_artwork(page)
        page.route("**/api/rescan", lambda route: route.abort())
        open_menu(page)
        rescan_button(page).click()
        expect(menu(page)).to_contain_text("Artwall cannot be reached")
        expect(page.locator("#scan-status")).to_have_text("Artwall cannot be reached")


def test_menu_tells_when_nobody_watches_the_art(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It is a matter for the menu and its badge, in plain words, not for the wall."""
    with open_wall(browser, art_root, tmp_path, script=FAKE_SCAN_EVENTS) as page:
        wait_for_artwork(page)
        unwatched = {"stale": True, "watch_error": "[Errno 28] inotify"}
        page.evaluate("(status) => tell(status)", unwatched)
        expect(menu_button(page).locator(".button-badge")).to_be_visible()
        expect(page.locator(".wall-notice")).to_have_count(0)
        panel = open_menu(page)
        expect(panel).to_contain_text("cannot notice changes in your art folder")
        expect(panel).not_to_contain_text("Errno")


@pytest.mark.parametrize("status", ["scanning", "failed"])
def test_wall_shows_a_commit_that_it_was_not_told_of(
    browser: Browser, art_root: Path, tmp_path: Path, status: str
) -> None:
    """A device that slept through a scan may only hear of the one after it."""
    with open_wall(browser, art_root, tmp_path, script=FAKE_SCAN_EVENTS) as page:
        wait_for_artwork(page)
        make_image(art_root / "Albums" / "While asleep.png", (1, 2, 3))
        answer = page.request.post("/api/rescan").json()
        page.evaluate("(status) => tell(status)", {**answer, "status": status})
        artwork_link(page, "While asleep").wait_for()

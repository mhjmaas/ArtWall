"""Browser coverage for the favorite toggle and the Favorites filter."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Page, Route, expect

from pages.filter_drawer import favorites, open_filters
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from support.server import running_server


@contextmanager
def open_wall(browser: Browser, art_root: Path, data_dir: Path) -> Iterator[Page]:
    """Open the wall of a fresh server once its artwork hangs."""
    with running_server(art_root, data_dir) as base_url:
        page = browser.new_page(
            base_url=base_url, viewport={"width": 1280, "height": 900}
        )
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def open_detail(page: Page, title: str) -> None:
    """Open an artwork's detail page from the wall."""
    artwork_link(page, title).click()
    page.get_by_role("heading", name=title, level=1).wait_for()


def wait_until(page: Page, requests: list[object]) -> None:
    """Wait until a route or request handler has collected something."""
    for _ in range(100):
        if requests:
            return
        page.wait_for_timeout(25)
    raise AssertionError("Expected a request")


def test_browser_favorites_filter_follows_the_detail_toggle(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Favorites are marked on the detail page and narrow the wall."""
    with open_wall(browser, art_root, tmp_path / "data") as page:
        assert page.locator("#wall").get_by_role("button").count() == 0
        for title in ("Sunset One", "Blue Ray"):
            open_detail(page, title)
            page.get_by_role("button", name="Favorite", exact=True).click()
            page.get_by_role("button", name="Favorited").wait_for()
            page.get_by_role("link", name="Back to wall").click()

        open_filters(page)
        favorites(page).focus()
        page.keyboard.press("Space")
        wait_for_titles(page, ["Sunset One", "Blue Ray"])

        page.keyboard.press("Escape")
        open_detail(page, "Sunset One")
        page.get_by_role("button", name="Favorited").click()
        page.get_by_role("button", name="Favorite", exact=True).wait_for()
        page.go_back()
        wait_for_titles(page, ["Blue Ray"])

        open_filters(page)
        favorites(page).uncheck()
        wait_for_titles(page, ["Copy", "Sunset One", "Blue Ray"])


def test_browser_newer_filter_wins_over_a_favorites_refresh(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A slow refresh after unfavoriting cannot replace a newer filtered wall."""
    with open_wall(browser, art_root, tmp_path / "data") as page:
        open_detail(page, "Blue Ray")
        page.get_by_role("button", name="Favorite", exact=True).click()
        page.get_by_role("button", name="Favorited").wait_for()
        page.go_back()
        open_filters(page)
        favorites(page).check()
        wait_for_titles(page, ["Blue Ray"])
        page.keyboard.press("Escape")
        open_detail(page, "Blue Ray")

        held: list[Route] = []
        page.route("**/api/art?*", held.append)
        page.get_by_role("button", name="Favorited").click()
        wait_until(page, held)
        page.unroute("**/api/art?*")

        page.go_back()
        open_filters(page)
        favorites(page).uncheck()
        page.get_by_role("searchbox", name="Search artwork").fill("sunset")
        wait_for_titles(page, ["Sunset One"])
        expect(page.locator("#wall")).to_have_attribute("aria-busy", "false")
        wait_for_titles(page, ["Sunset One"])


def test_browser_favorite_failure_can_be_retried(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A failed toggle preserves state and allows a successful retry."""
    with open_wall(browser, art_root, tmp_path / "data") as page:
        open_detail(page, "Sunset One")
        page.route("**/favorite", lambda route: route.fulfill(status=500))
        favorite = page.get_by_role("button", name="Favorite", exact=True)
        favorite.click()
        failure = page.get_by_role("alert").filter(
            has_text="Favorite could not be updated"
        )
        failure.wait_for()
        assert favorite.get_attribute("aria-pressed") == "false"

        page.unroute("**/favorite")
        favorite.click()
        page.get_by_role("button", name="Favorited").wait_for()
        assert failure.count() == 0


def test_browser_favorite_change_finishes_after_leaving(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The wall learns the result of a change that the page did not wait for."""
    with open_wall(browser, art_root, tmp_path / "data") as page:
        open_detail(page, "Copy")
        held: list[Route] = []
        page.route("**/favorite", held.append)
        page.get_by_role("button", name="Favorite", exact=True).click()
        wait_until(page, held)

        page.keyboard.press("ArrowRight")
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()
        for route in held:
            route.continue_()
        page.keyboard.press("ArrowLeft")
        page.get_by_role("button", name="Favorited").wait_for()

        page.get_by_role("link", name="Back to wall").click()
        open_filters(page)
        favorites(page).check()
        wait_for_titles(page, ["Copy"])
        page.keyboard.press("Escape")
        open_detail(page, "Copy")
        held.clear()
        page.get_by_role("button", name="Favorited").click()
        wait_until(page, held)
        page.keyboard.press("Escape")
        wait_for_titles(page, ["Copy"])
        held[0].continue_()
        wait_for_titles(page, [])

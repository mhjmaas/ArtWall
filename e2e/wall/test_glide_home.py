"""Browser coverage for the wall that glides back to its start."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link, ledge_logo
from pages.wall_menu import menu, open_menu
from pages.wall_place import scroll_to
from support.folder_walls import DESKTOP, PHONE
from support.numbered_walls import numbered_wall

# The browser fixture leaves out motion, and these tests are about it.
MOVING = "no-preference"
# Notes at every frame of the glide where the wall is moved to.
WATCH = """() => {
    window.seen = [];
    window.over = false;
    const look = () => {
        const art = document.querySelector('.wall-run-art');
        if (art.getAnimations().length > 0) {
            window.seen.push(new DOMMatrix(getComputedStyle(art).transform).m41);
        } else if (window.seen.length > 0) {
            window.over = true;
            return;
        }
        requestAnimationFrame(look);
    };
    look();
}"""
UNDER_WAY = "window.seen.length > 3 && !window.over"
AT_START = "document.querySelector('.wall-scroller').scrollLeft === 0"
FORGOTTEN = "localStorage.getItem('artwall-place') === null"


def expect_rest_at_start(page: Page) -> None:
    """The wall is where it always starts, and works again."""
    page.wait_for_function("window.over")
    assert page.evaluate(AT_START)
    expect(artwork_link(page, "Piece 000")).to_be_in_viewport()
    expect(page.locator("[inert]")).to_have_count(0)
    page.wait_for_function(FORGOTTEN)


@pytest.mark.parametrize("far", [2600, 9000], ids=["short", "long"])
def test_the_logo_glides_back_to_the_start(
    browser: Browser, tmp_path: Path, far: int
) -> None:
    """All the way, or without the middle of a long way. It never turns back."""
    options = {"viewport": DESKTOP, "reduced_motion": MOVING}
    with numbered_wall(browser, tmp_path, 260, **options) as page:
        scroll_to(page, far)
        page.evaluate(WATCH)
        ledge_logo(page).click()
        expect_rest_at_start(page)
        seen = page.evaluate("window.seen")
        assert len(seen) > 5
        assert seen == sorted(seen)
        assert seen[-1] > DESKTOP["width"]


def test_the_menu_of_a_phone_glides_back_too(browser: Browser, tmp_path: Path) -> None:
    options = {"viewport": PHONE, "reduced_motion": MOVING}
    with numbered_wall(browser, tmp_path, 120, **options) as page:
        scroll_to(page, 2600)
        page.evaluate(WATCH)
        open_menu(page)
        menu(page).get_by_role("button", name="Back to the start").click()
        expect_rest_at_start(page)
        assert len(page.evaluate("window.seen")) > 5


@pytest.mark.parametrize("way", ["click", "Escape"])
def test_a_press_on_the_way_goes_to_the_start_at_once(
    browser: Browser, tmp_path: Path, way: str
) -> None:
    """It opens no artwork that happens to pass."""
    options = {"viewport": DESKTOP, "reduced_motion": MOVING}
    with numbered_wall(browser, tmp_path, 260, **options) as page:
        scroll_to(page, 9000)
        page.evaluate(WATCH)
        ledge_logo(page).click()
        page.wait_for_function(UNDER_WAY)
        if way == "click":
            page.mouse.click(700, 400)
        else:
            page.keyboard.press(way)
        expect_rest_at_start(page)
        assert page.evaluate("location.pathname") == "/"


def test_a_window_that_changes_on_the_way_still_shows_the_start(
    browser: Browser, tmp_path: Path
) -> None:
    options = {"viewport": DESKTOP, "reduced_motion": MOVING}
    with numbered_wall(browser, tmp_path, 260, **options) as page:
        scroll_to(page, 9000)
        page.evaluate(WATCH)
        ledge_logo(page).click()
        page.wait_for_function(UNDER_WAY)
        page.set_viewport_size({"width": 1000, "height": 700})
        expect_rest_at_start(page)

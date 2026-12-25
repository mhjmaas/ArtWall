"""Browser coverage for the logo that is painted at the start of the wall."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, FloatRect, Locator, Page, expect

from pages.filter_drawer import close_filters, open_filters
from pages.wall import first_heading, ledge_logo, painted_logo
from support.folder_walls import (
    DESKTOP,
    LANDSCAPE_PHONE,
    PHONE,
    SMALL_PHONE,
    TABLET,
    open_folders,
)

SCREENS = [DESKTOP, TABLET, PHONE, SMALL_PHONE]

# Scroll away and back a few times, and look at both in every frame.
TURNS = """async (pause) => {
    const scroller = document.querySelector('.wall-scroller');
    const logo = document.querySelector('.ledge-logo');
    const search = document.querySelector('.search-field');
    const wide = search.getBoundingClientRect().left;
    const seen = { frames: 0, overlaps: [], shown: 0, between: 0 };
    let going = true;
    const look = () => {
        const { opacity, visibility } = getComputedStyle(logo);
        const drawn = visibility === 'visible' ? Number(opacity) : 0;
        const { left } = search.getBoundingClientRect();
        const { right } = logo.getBoundingClientRect();
        seen.frames += 1;
        seen.shown = Math.max(seen.shown, drawn);
        seen.between += left > wide + 1 && left < right ? 1 : 0;
        if (drawn > 0 && left < right) {
            seen.overlaps.push([drawn, left, right]);
        }
        if (going) {
            requestAnimationFrame(look);
        }
    };
    look();
    for (const place of [900, 0, 900, 0, 900, 0]) {
        scroller.scrollLeft = place;
        await new Promise((resolve) => setTimeout(resolve, pause));
    }
    await new Promise((resolve) => setTimeout(resolve, 600));
    going = false;
    return seen;
}"""


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


def _first_artwork(page: Page) -> FloatRect:
    return _box(page.locator('#wall [data-place="0"]'))


@pytest.mark.parametrize("screen", SCREENS)
def test_the_logo_is_above_the_first_heading(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """It is in line with the heading, and clear of that and of the art."""
    with open_folders(browser, tmp_path, {"1888": 9, "Top 10": 11}, screen) as page:
        logo = _box(painted_logo(page))
        heading = _box(first_heading(page))
        assert logo["x"] == pytest.approx(heading["x"], abs=1)
        assert logo["y"] + logo["height"] < heading["y"]
        assert logo["x"] + logo["width"] < _first_artwork(page)["x"]


@pytest.mark.parametrize("screen", SCREENS)
def test_art_without_a_heading_leaves_room_for_the_logo(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    with open_folders(browser, tmp_path, {"": 12}, screen) as page:
        logo = _box(painted_logo(page))
        assert logo["x"] + logo["width"] < _first_artwork(page)["x"]


@pytest.mark.parametrize("width", [1440, 820, 640])
def test_the_logo_moves_away_and_shows_on_the_ledge(
    browser: Browser, tmp_path: Path, width: int
) -> None:
    """One of both is on the screen. Without the one on the ledge, the search field
    has its place, and nothing else there moves."""
    screen = {"width": width, "height": 900}
    with open_folders(browser, tmp_path, {"By Style": 60}, screen) as page:
        search = page.get_by_role("search")
        filters = page.get_by_role("button", name="Filters")
        expect(painted_logo(page)).to_be_in_viewport()
        expect(ledge_logo(page)).to_be_hidden()
        wide = _box(search)
        after = _box(filters)
        assert wide["x"] == pytest.approx(24, abs=1)

        page.keyboard.press("PageDown")
        expect(painted_logo(page)).not_to_be_in_viewport()
        expect(ledge_logo(page)).to_be_visible()
        logo = _box(ledge_logo(page))
        narrow = _box(search)
        assert logo["x"] == pytest.approx(24, abs=1)
        assert narrow["x"] == pytest.approx(logo["x"] + logo["width"] + 20, abs=1)
        assert _box(filters) == pytest.approx(after, abs=1)

        ledge_logo(page).click()
        expect(painted_logo(page)).to_be_in_viewport()
        expect(ledge_logo(page)).to_be_hidden()
        assert _box(search) == pytest.approx(wide, abs=1)


@pytest.mark.parametrize("pause", [60, 180, 300, 600])
def test_the_logo_and_the_search_field_take_turns(
    browser: Browser, tmp_path: Path, pause: int
) -> None:
    """They never overlap, also when the wall turns back while they are on their way."""
    with open_folders(browser, tmp_path, {"By Style": 60}) as page:
        page.emulate_media(reduced_motion="no-preference")
        seen = page.evaluate(TURNS, pause)
        assert seen["overlaps"] == []
        assert seen["frames"] > 20
        if pause == 600:
            assert seen["shown"] == 1
            assert seen["between"] > 0


def test_the_keyboard_keeps_its_place_on_the_ledge(
    browser: Browser, tmp_path: Path
) -> None:
    """The way back to the start stays while it has the focus."""
    with open_folders(browser, tmp_path, {"By Style": 60}) as page:
        page.keyboard.press("PageDown")
        expect(ledge_logo(page)).to_be_visible()
        page.get_by_role("searchbox").focus()
        page.keyboard.press("Shift+Tab")
        expect(ledge_logo(page)).to_be_focused()
        page.keyboard.press("Enter")
        expect(painted_logo(page)).to_be_in_viewport()
        expect(ledge_logo(page)).to_be_focused()
        page.keyboard.press("Tab")
        expect(ledge_logo(page)).to_be_hidden()


def test_a_wall_too_low_for_the_logo_has_it_on_the_ledge(
    browser: Browser, tmp_path: Path
) -> None:
    folders = {"By Style": 12}
    with open_folders(browser, tmp_path, folders, LANDSCAPE_PHONE) as page:
        expect(painted_logo(page)).to_have_count(0)
        expect(ledge_logo(page)).to_be_visible()


# Counts the frames of a glide that moves the wall itself, and where it is scrolled.
WATCH_GLIDE = """() => {
    const scroller = document.querySelector('.wall-scroller');
    window.glide = { frames: 0, scrolled: [], over: false };
    const look = () => {
        const art = scroller?.querySelector('.wall-run-art');
        if (art?.getAnimations().length) {
            window.glide.frames += 1;
            window.glide.scrolled.push(scroller.scrollLeft);
        } else if (window.glide.frames > 0) {
            window.glide.over = true;
            return;
        }
        requestAnimationFrame(look);
    };
    look();
}"""


def test_the_ledge_logo_glides_back_to_the_start(
    browser: Browser, tmp_path: Path
) -> None:
    """The way back glides along the wall, and rests where the wall begins."""
    with open_folders(browser, tmp_path, {"By Style": 60}) as page:
        page.emulate_media(reduced_motion="no-preference")
        away = 900
        page.evaluate(
            f"document.querySelector('.wall-scroller').scrollLeft = {away}"
        )
        expect(ledge_logo(page)).to_be_visible()
        page.evaluate(WATCH_GLIDE)
        ledge_logo(page).click()
        page.wait_for_function("() => window.glide.over")
        glide = page.evaluate("window.glide")
        # The browser moved the wall by itself, and the scroll only goes back at the end.
        assert glide["frames"] > 5
        assert set(glide["scrolled"]) == {away}
        expect(painted_logo(page)).to_be_in_viewport()
        expect(ledge_logo(page)).to_be_hidden()
        assert (
            page.evaluate("document.querySelector('.wall-scroller').scrollLeft") == 0
        )


def test_a_press_on_the_way_stands_the_glide_still(
    browser: Browser, tmp_path: Path
) -> None:
    """The user's own scrolling takes over from where the wall is on its way back."""
    with open_folders(browser, tmp_path, {"By Style": 60}) as page:
        page.emulate_media(reduced_motion="no-preference")
        away = 3000
        page.evaluate(
            f"document.querySelector('.wall-scroller').scrollLeft = {away}"
        )
        expect(ledge_logo(page)).to_be_visible()
        ledge_logo(page).click()
        # While the wall is well on its way back, a key stands it still.
        page.wait_for_function(
            """() => {
                const art = document.querySelector('.wall-run-art');
                const [motion] = art?.getAnimations() ?? [];
                return motion && motion.effect.getComputedTiming().progress > 0.5;
            }"""
        )
        page.keyboard.press("ArrowRight")
        page.wait_for_function(
            "() => !document.querySelector('.wall-run-art')?.getAnimations().length"
        )
        left = page.evaluate("document.querySelector('.wall-scroller').scrollLeft")
        assert 0 < left < away


@pytest.mark.parametrize(("height", "on_wall"), [(1180, True), (720, False)])
def test_the_filter_drawer_leaves_one_logo(
    browser: Browser, tmp_path: Path, height: int, on_wall: bool
) -> None:
    """Above the drawer the wall is lower, and may have no room for it."""
    screen = {"width": 1440, "height": height}
    with open_folders(browser, tmp_path, {"By Style": 12}, screen) as page:
        expect(painted_logo(page)).to_have_count(1)
        open_filters(page)
        expect(painted_logo(page)).to_have_count(1 if on_wall else 0)
        expect(ledge_logo(page)).to_be_visible(visible=not on_wall)
        close_filters(page)
        expect(painted_logo(page)).to_have_count(1)
        expect(ledge_logo(page)).to_be_hidden()

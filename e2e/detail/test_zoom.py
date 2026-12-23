"""Browser coverage for zooming between the wall and an artwork's detail page."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page

from pages.filter_drawer import drawer, open_filters
from pages.wall import artwork_link
from support.folder_walls import PHONE
from support.numbered_walls import numbered_wall, wait_for_detail, wait_for_zoom

DESKTOP = {"width": 1440, "height": 900}
# The browser fixture leaves out motion, and these tests are about it.
MOVING = {"reduced_motion": "no-preference"}

# Notes every part of the zoom that moves, until the zoom is over.
WATCH_ZOOM = """() => {
    const seen = new Set();
    window.zoomSeen = new Promise((resolve) => {
        const look = () => {
            const zooming = document.documentElement.dataset.zoom !== undefined;
            // The slide to another artwork may still be going on before the zoom.
            for (const motion of zooming ? document.getAnimations() : []) {
                const part = motion.effect?.pseudoElement;
                if (part?.startsWith('::view-transition')) {
                    seen.add(`${part} ${motion.animationName ?? 'camera'}`);
                }
            }
            if (seen.size > 0 && !zooming) {
                resolve([...seen]);
            } else {
                requestAnimationFrame(look);
            }
        };
        requestAnimationFrame(look);
    });
}"""

# Notes where the open wall has an artwork when the browser pictures it for the zoom.
NOTE_PICTURED = """(link) => {
    const start = document.startViewTransition.bind(document);
    document.startViewTransition = (change) => start(() => {
        const place = CSS.escape(link.dataset.place);
        const hung = document.querySelector(`#wall [data-place="${place}"]`);
        if (hung) {
            const { left, top } = hung.getBoundingClientRect();
            window.pictured = [left, top];
        }
        return change();
    });
}"""

ON_SCREEN = """(title) => {
    const link = [...document.querySelectorAll('#wall [data-artwork-id]')]
        .find((link) => link.ariaLabel.startsWith(`${title},`));
    const box = link?.getBoundingClientRect();
    return Boolean(box) && box.left >= 0 && box.right <= window.innerWidth;
}"""


def watched_zoom(page: Page, action: Callable[[], object]) -> set[str]:
    """Do something and tell which parts of the zoom that follows moved, and how."""
    page.evaluate(WATCH_ZOOM)
    action()
    seen: list[str] = page.evaluate("window.zoomSeen")
    return set(seen)


def moved(seen: set[str], part: str) -> set[str]:
    """How one part of the zoom moved, by the names of its motions."""
    return {entry.split(" ", 1)[1] for entry in seen if entry.startswith(part + " ")}


def test_opening_zooms_in_and_closing_zooms_out(
    browser: Browser, tmp_path: Path
) -> None:
    """The frame moves between the wall and the page, and the wall moves along."""
    with numbered_wall(browser, tmp_path, 40, viewport=DESKTOP, **MOVING) as page:
        seen = watched_zoom(page, lambda: artwork_link(page, "Piece 004").click())
        wait_for_detail(page, "Piece 004")
        assert moved(seen, "::view-transition-old(zoom-artwork)")
        assert moved(seen, "::view-transition-new(zoom-artwork)")
        assert "camera" in moved(seen, "::view-transition-old(root)")
        assert moved(seen, "::view-transition-new(zoom-label)") == {"zoom-label-grow"}
        # The page has no motion of its own that would come after the zoom.
        assert page.locator(".detail-picture-opening").count() == 0

        seen = watched_zoom(page, lambda: page.keyboard.press("Escape"))
        artwork_link(page, "Piece 004").wait_for()
        assert moved(seen, "::view-transition-old(zoom-artwork)")
        assert moved(seen, "::view-transition-new(zoom-artwork)")
        assert "camera" in moved(seen, "::view-transition-new(root)")
        assert moved(seen, "::view-transition-old(zoom-label)") == {
            "zoom-label-shrink"
        }

        seen = watched_zoom(page, lambda: artwork_link(page, "Piece 005").click())
        wait_for_detail(page, "Piece 005")
        seen = watched_zoom(page, page.go_back)
        artwork_link(page, "Piece 005").wait_for()
        assert "camera" in moved(seen, "::view-transition-new(root)")


def test_from_the_wall_above_the_filters_it_starts_where_the_artwork_hangs(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall does not hang again first, and the drawer goes down by itself."""
    with numbered_wall(browser, tmp_path, 40, viewport=DESKTOP, **MOVING) as page:
        open_filters(page)
        page.wait_for_function(
            "document.getAnimations().every((one) => one.playState !== 'running')"
        )
        link = artwork_link(page, "Piece 004")
        link.evaluate(NOTE_PICTURED)
        box = link.bounding_box()
        assert box is not None

        seen = watched_zoom(page, link.click)
        wait_for_detail(page, "Piece 004")
        assert page.evaluate("window.pictured") == pytest.approx(
            [box["x"], box["y"]], abs=1
        )
        assert moved(seen, "::view-transition-old(zoom-artwork)")
        assert moved(seen, "::view-transition-old(zoom-drawer)") == {"zoom-drawer-go"}

        page.keyboard.press("Escape")
        link.wait_for()
        wait_for_zoom(page)
        assert drawer(page).count() == 0


def test_a_sheet_goes_down_from_the_artwork_that_was_found_in_it(
    browser: Browser, tmp_path: Path
) -> None:
    """It is no part of the wall that comes closer."""
    with numbered_wall(browser, tmp_path, 12, viewport=PHONE, **MOVING) as page:
        sheet = open_filters(page)
        page.get_by_role("searchbox").fill("Piece 001")
        found = sheet.get_by_role("link", name="Piece 001")
        found.wait_for()
        seen = watched_zoom(page, found.click)
        wait_for_detail(page, "Piece 001")
        assert moved(seen, "::view-transition-old(zoom-drawer)") == {"zoom-drawer-go"}
        page.go_back()
        artwork_link(page, "Piece 001").wait_for()
        assert drawer(page).count() == 0


def test_the_wall_comes_back_with_the_artwork_that_was_open(
    browser: Browser, tmp_path: Path
) -> None:
    """After going on far enough, closing shows the last artwork on the wall."""
    with numbered_wall(browser, tmp_path, 120, viewport=DESKTOP, **MOVING) as page:
        artwork_link(page, "Piece 002").click()
        wait_for_detail(page, "Piece 002")
        for number in range(3, 60):
            page.keyboard.press("ArrowRight")
            wait_for_detail(page, f"Piece {number:03d}")

        seen = watched_zoom(page, lambda: page.keyboard.press("Escape"))
        artwork_link(page, "Piece 059").wait_for()
        wait_for_zoom(page)
        assert page.evaluate(ON_SCREEN, "Piece 059")
        assert moved(seen, "::view-transition-old(zoom-artwork)")
        assert moved(seen, "::view-transition-new(zoom-artwork)")


def test_an_artwork_opened_by_its_address_zooms_out_to_the_wall(
    browser: Browser, tmp_path: Path
) -> None:
    """Without a wall before it, the page comes closer by itself, and still leaves."""
    with numbered_wall(browser, tmp_path, 40, viewport=DESKTOP, **MOVING) as page:
        artwork_link(page, "Piece 008").click()
        wait_for_detail(page, "Piece 008")
        page.goto(urlsplit(page.url).path)
        wait_for_detail(page, "Piece 008")
        assert page.locator(".detail-picture-opening").count() == 1

        seen = watched_zoom(
            page, lambda: page.get_by_role("link", name="Back to wall").click()
        )
        artwork_link(page, "Piece 008").wait_for()
        # Its frame lands in its place on the wall.
        assert moved(seen, "::view-transition-old(zoom-artwork)")
        assert moved(seen, "::view-transition-new(zoom-artwork)")


def test_a_double_click_opens_the_artwork_once(
    browser: Browser, tmp_path: Path
) -> None:
    """Opening waits a frame for the zoom, which a second click does not repeat."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        entries = page.evaluate("history.length")
        artwork_link(page, "Piece 003").dblclick()
        wait_for_detail(page, "Piece 003")
        wait_for_zoom(page)
        assert page.evaluate("history.length") == entries + 1


def test_reduced_motion_opens_and_closes_at_once(
    browser: Browser, tmp_path: Path
) -> None:
    """Without motion, the page changes without a zoom."""
    with numbered_wall(
        browser, tmp_path, 12, viewport=DESKTOP, reduced_motion="reduce"
    ) as page:
        page.evaluate(
            """() => {
                const zoom = document.startViewTransition.bind(document);
                window.zooms = 0;
                document.startViewTransition = (...options) => {
                    window.zooms += 1;
                    return zoom(...options);
                };
            }"""
        )
        artwork_link(page, "Piece 003").click()
        wait_for_detail(page, "Piece 003")
        page.keyboard.press("Escape")
        artwork_link(page, "Piece 003").wait_for()
        assert page.evaluate("window.zooms") == 0

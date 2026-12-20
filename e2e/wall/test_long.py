"""Browser coverage for a wall wider than browsers allow one element to be."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser

from pages.wall import artwork_link, wait_for_artwork
from support.numbered_walls import fake_catalog
from support.server import running_server

DESKTOP = {"width": 1440, "height": 900}
SCROLL_LEFT = "document.querySelector('.wall-scroller').scrollLeft"


def test_very_long_wall_stays_exact(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A wall wider than a browser allows still scrolls, jumps, and takes focus."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=DESKTOP, reduced_motion="reduce"
        )
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        total = 400_000
        fake_catalog(page, [("", total)])
        page.reload()
        first = artwork_link(page, "Work 0")
        first.focus()
        start = first.bounding_box()

        page.keyboard.press("End")
        last = artwork_link(page, f"Work {total - 1}")
        last.wait_for()
        box = last.bounding_box()
        assert box is not None and 0 < box["x"] < DESKTOP["width"] - box["width"]

        page.keyboard.press("Tab")
        second = artwork_link(page, "Work 1")
        second.wait_for()
        box = second.bounding_box()
        assert box is not None and 0 <= box["x"] < DESKTOP["width"] - box["width"]

        # Crossing from one stretch of the wall to the next leaves no jump.
        page.mouse.move(700, 300)
        page.evaluate("document.querySelector('.wall-scroller').scrollLeft = 3740000")
        page.wait_for_function(
            "() => document.querySelectorAll('[data-artwork-id]').length > 20"
        )
        page.wait_for_function("() => !document.querySelector('[data-empty-place]')")
        marker = page.evaluate(
            """() => [...document.querySelectorAll('[data-artwork-id]')]
                .find((link) => link.getBoundingClientRect().left > 720)
                .ariaLabel.split(',')[0]"""
        )
        before = artwork_link(page, marker).bounding_box()
        assert before is not None
        for _ in range(3):
            page.mouse.wheel(0, 5000)
        for _ in range(3):
            page.mouse.wheel(0, -5000)
        page.wait_for_function(
            """([title, x]) => {
                const link = [...document.querySelectorAll('[data-artwork-id]')]
                    .find((link) => link.ariaLabel.startsWith(`${title},`));
                return link && Math.abs(link.getBoundingClientRect().left - x) < 1;
            }""",
            arg=[marker, before["x"]],
        )
        assert page.evaluate(SCROLL_LEFT) < 3_000_000

        page.keyboard.press("Home")
        page.wait_for_function(f"{SCROLL_LEFT} === 0")
        assert first.bounding_box() == start

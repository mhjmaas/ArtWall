"""Browser coverage for the distance to the wall, from two rows to six."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.wall import artwork_link, wait_for_artwork
from pages.wall_steps import CALM, ROWS, back, closer
from support.files import make_image
from support.folder_walls import (
    DESKTOP,
    HEADING_PROBLEMS,
    PHONE,
    TABLET,
    heading_words,
    open_folders,
)
from support.numbered_walls import fake_catalog, numbered_wall, wait_for_detail
from support.server import running_server
from support.waiting import next_frames

LANDSCAPE_PHONE = {"width": 844, "height": 390}
# Labels that touch an artwork, another label, or an edge of the wall.
LABEL_PROBLEMS = """() => {
    const boxes = (selector) => [...document.querySelectorAll(selector)]
        .map((one) => one.getBoundingClientRect());
    const overlap = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 &&
        a.top < b.bottom - 1 && b.top < a.bottom - 1;
    const wall = document.querySelector('#wall').getBoundingClientRect();
    const labels = boxes('.hanging-label');
    const others = [...boxes('#wall a'), ...labels];
    return labels.filter((label) => label.bottom > wall.bottom ||
        others.filter((other) => overlap(label, other)).length !== 1).length;
}"""


def test_steps_change_the_rows_between_two_and_six(
    browser: Browser, tmp_path: Path
) -> None:
    """Each step is one row, and a button stops at its limit but keeps focus."""
    with numbered_wall(browser, tmp_path, 130, **CALM) as page:
        assert page.evaluate(ROWS) == 4
        for rows in (3, 2):
            expect(closer(page)).to_be_enabled()
            closer(page).click()
            assert page.evaluate(ROWS) == rows
        expect(closer(page)).to_be_disabled()
        expect(closer(page)).to_be_focused()
        page.keyboard.press("Enter")
        assert page.evaluate(ROWS) == 2

        back(page).focus()
        for rows in (3, 4, 5, 6):
            expect(back(page)).to_be_enabled()
            page.keyboard.press("Enter")
            assert page.evaluate(ROWS) == rows
        expect(back(page)).to_be_disabled()
        expect(closer(page)).to_be_enabled()
        assert back(page).get_attribute("title") == "Step back"


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, {"width": 1000, "height": 560}])
def test_the_closest_distance_has_labels(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Every artwork has one label below it, clear of everything else."""
    art = tmp_path / "art"
    long = "A title that goes on and on about the harbor at dawn " * 4
    labels = {
        "Piece_001": {"title": "Harbor", "artist": "Ada Vale"},
        "Piece_002": {"title": long, "artist": long},
        "Piece_003": {"title": "x" * 200},
    }
    for name, fields in labels.items():
        make_image(art / f"{name}.png", (1, 2, 3))
        (art / f"{name}.json").write_text(json.dumps(fields), encoding="utf-8")
    with numbered_wall(browser, tmp_path, 60, **{**CALM, "viewport": screen}) as page:
        assert page.locator(".hanging-label").count() == 0
        while closer(page).get_attribute("aria-disabled") != "true":
            closer(page).click()
        harbor = artwork_link(page, "Harbor")
        assert harbor.inner_text().split("\n") == ["Harbor", "Ada Vale"]
        untitled = artwork_link(page, "Piece 000")
        assert untitled.inner_text().split("\n") == ["Piece 000", "Artist unknown"]
        for _ in range(6):
            page.wait_for_function("!document.querySelector('[data-empty-place]')")
            assert page.evaluate(
                """() => [...document.querySelectorAll('#wall [data-artwork-id]')]
                    .every((link) => link.querySelectorAll('.hanging-label').length === 1)"""
            )
            assert page.evaluate(LABEL_PROBLEMS) == 0
            page.keyboard.press("PageDown")
        page.keyboard.press("Home")
        # Pointing and focusing add no second label.
        untitled.hover()
        harbor.focus()
        assert page.get_by_text("Harbor", exact=True).count() == 1
        assert page.get_by_text("Piece 000", exact=True).count() == 1


def test_the_distance_is_remembered(browser: Browser, tmp_path: Path) -> None:
    """The rows stay the same after a reload, a detail page, and a resize."""
    with numbered_wall(browser, tmp_path, 130, **CALM) as page:
        # Until it is chosen, the distance follows the window.
        page.set_viewport_size(TABLET)
        page.wait_for_function(f"({ROWS})() === 5")
        page.set_viewport_size(DESKTOP)
        page.wait_for_function(f"({ROWS})() === 4")
        closer(page).click()
        page.reload()
        wait_for_artwork(page)
        assert page.evaluate(ROWS) == 3
        page.set_viewport_size(TABLET)
        # By then the artwork hangs for the new size, with room for 5 rows.
        page.wait_for_function("document.querySelector('#wall a').clientHeight > 250")
        assert page.evaluate(ROWS) == 3

        page.evaluate("localStorage.setItem('artwall-rows', '40')")
        page.reload()
        wait_for_artwork(page)
        assert page.evaluate(ROWS) == 5


def test_stepping_works_without_storage(browser: Browser, tmp_path: Path) -> None:
    """A browser that blocks storage keeps the distance until the page reloads."""
    with numbered_wall(browser, tmp_path, 60, **CALM) as page:
        page.add_init_script(
            """Object.defineProperty(window, 'localStorage', {
                get() { throw new DOMException('Blocked', 'SecurityError'); }
            })"""
        )
        page.reload()
        wait_for_artwork(page)
        closer(page).click()
        assert page.evaluate(ROWS) == 3
        artwork_link(page, "Piece 000").click()
        wait_for_detail(page, "Piece 000")
        page.get_by_role("link", name="Back to wall").click()
        wait_for_artwork(page)
        assert page.evaluate(ROWS) == 3


def test_phones_keep_their_layout_and_tablets_have_room(
    browser: Browser, tmp_path: Path
) -> None:
    """Phones ignore a chosen distance, and a tablet's ledge is not crowded."""
    with numbered_wall(browser, tmp_path, 60, **{**CALM, "viewport": PHONE}) as page:
        places = "() => [...document.querySelectorAll('#wall a')].map((a) => a.style.cssText)"
        for screen in (PHONE, LANDSCAPE_PHONE):
            page.set_viewport_size(screen)
            page.evaluate("localStorage.clear()")
            page.reload()
            wait_for_artwork(page)
            expect(closer(page)).to_have_count(0)
            expect(back(page)).to_have_count(0)
            before = page.evaluate(places)
            page.evaluate("localStorage.setItem('artwall-rows', '6')")
            page.reload()
            wait_for_artwork(page)
            assert page.evaluate(places) == before

        page.set_viewport_size(TABLET)
        expect(back(page)).to_be_disabled()
        buttons = [back(page), closer(page), page.get_by_role("button", name="Filters")]
        rights = [box["x"] for box in (one.bounding_box() for one in buttons) if box]
        assert rights == sorted(rights, reverse=True)
        search = page.get_by_role("searchbox").bounding_box()
        assert search is not None and search["width"] > 300
        assert page.evaluate("document.documentElement.scrollWidth") == 820


def test_headings_fit_at_every_distance(browser: Browser, tmp_path: Path) -> None:
    """Folder names stay clear of the artwork from near and from far."""
    folders = {
        "Schuttersstukken en groepsportretten uit de zeventiende eeuw": 13,
        "Deep/" + "Level of nesting/" * 6 + "Leaf": 3,
        "x" * 200: 2,
        "Top 10": 10,
    }
    with open_folders(browser, tmp_path, folders) as page:
        page.evaluate("localStorage.setItem('artwall-rows', '6')")
        page.reload()
        for rows in (6, 5, 4, 3, 2):
            wait_for_artwork(page)
            seen = set()
            page.keyboard.press("Home")
            for _ in range(20):
                assert page.evaluate(HEADING_PROBLEMS) == []
                seen |= {words[0] for words in heading_words(page)}
                page.keyboard.press("PageDown")
                next_frames(page)
            assert len(seen) == len(folders)
            if rows > 2:
                closer(page).click()


def test_a_large_wall_at_both_ends_of_the_distance(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """80,000 artworks stay exact from near, and few are in the page from far."""
    total = 80_000
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, **CALM)
        page.goto("/")
        wait_for_artwork(page)
        fake_catalog(page, [("", total)])
        page.reload()
        for _ in range(2):
            closer(page).click()
        page.keyboard.press("End")
        last = artwork_link(page, f"Work {total - 1}")
        last.wait_for()
        box = last.bounding_box()
        assert box is not None and 0 < box["x"] < DESKTOP["width"] - box["width"]

        for _ in range(4):
            back(page).click()
            page.wait_for_function("!document.querySelector('[data-empty-place]')")
            assert page.locator("#wall a").count() < 250
            expect(last).to_be_in_viewport()

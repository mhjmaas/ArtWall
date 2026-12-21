"""Browser coverage for what stays in view when the distance to the wall changes."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.filter_drawer import close_filters, open_filters, show
from pages.wall import artwork_link, wait_for_artwork
from pages.wall_steps import (
    CALM,
    NEAREST_CENTER,
    ROWS,
    SCROLL_LEFT,
    back,
    closer,
    scroll_to,
)
from support.files import make_image
from support.folder_walls import DESKTOP, TABLET, open_folders
from support.numbered_walls import numbered_wall, wait_for_detail


@pytest.mark.parametrize("screen", [DESKTOP, TABLET])
def test_the_artwork_in_the_middle_stays_in_view(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Stepping keeps that artwork whole on screen, and does not drift."""
    options = {**CALM, "viewport": screen}
    with numbered_wall(browser, tmp_path, 260, **options) as page:
        closer(page).click()
        assert page.evaluate(SCROLL_LEFT) == 0
        back(page).click()

        page.mouse.move(400, 300)
        page.mouse.wheel(0, 2400)
        page.wait_for_function(f"{SCROLL_LEFT} === 2400")
        kept = page.evaluate(NEAREST_CENTER)
        start = artwork_link(page, kept).bounding_box()
        moves = [closer] * 4 + [back] * 4 + [closer] * 4
        for move in moves:
            if move(page).get_attribute("aria-disabled") == "true":
                continue
            move(page).click()
            box = artwork_link(page, kept).bounding_box()
            assert box is not None
            assert box["x"] >= 0 and box["x"] + box["width"] <= screen["width"]
        while page.evaluate(ROWS) < (4 if screen == DESKTOP else 5):
            back(page).click()
        assert artwork_link(page, kept).bounding_box() == pytest.approx(start, abs=1)


def test_artwork_beside_a_heading_stays_in_view(
    browser: Browser, tmp_path: Path
) -> None:
    """The kept artwork is whole on screen, even when its middle was not before."""
    folders = {"Long folder name for a heading": 5, "Another long name": 5, "Z": 5}
    with open_folders(browser, tmp_path, folders, TABLET) as page:
        for x in range(400, 3400, 100):
            page.evaluate("localStorage.setItem('artwall-rows', '2')")
            page.reload()
            wait_for_artwork(page)
            page.keyboard.press("Home")
            scroll_to(page, x)
            kept = page.evaluate(NEAREST_CENTER)
            back(page).click()
            box = artwork_link(page, kept).bounding_box()
            assert box is not None
            assert box["x"] >= 0 and box["x"] + box["width"] <= TABLET["width"]


def test_the_kept_artwork_survives_a_visit_and_a_rescan(
    browser: Browser, tmp_path: Path
) -> None:
    """After a step, the same artwork stays in its place on the screen."""
    with numbered_wall(browser, tmp_path, 130, **CALM) as page:
        scroll_to(page, 2400)
        page.wait_for_function("!document.querySelector('[data-empty-place]')")
        kept = page.evaluate(NEAREST_CENTER)
        back(page).click()
        before = artwork_link(page, kept).bounding_box()

        artwork_link(page, kept).click()
        wait_for_detail(page, kept)
        page.get_by_role("link", name="Back to wall").click()
        wait_for_artwork(page)
        assert artwork_link(page, kept).bounding_box() == before

        # One more artwork at the start moves every position.
        make_image(tmp_path / "art" / "A_first.png", (200, 200, 10))
        page.request.post("/api/rescan")
        open_filters(page)
        expect(show(page)).to_have_text("Show 131 works")
        close_filters(page)
        box = artwork_link(page, kept).bounding_box()
        assert box is not None and before is not None
        center = box["x"] + box["width"] / 2
        assert center == pytest.approx(before["x"] + before["width"] / 2, abs=1)


def test_artworks_glide_to_their_new_places(browser: Browser, tmp_path: Path) -> None:
    """Pictures on screen stay loaded on the way, also when steps follow quickly."""
    options = {**CALM, "reduced_motion": "no-preference"}
    with numbered_wall(browser, tmp_path, 130, **options) as page:
        page.wait_for_function(
            """() => document.querySelectorAll('#wall [data-picture=loaded]').length > 15
                && document.querySelectorAll('#wall a')[3]
                    ?.querySelector('[data-picture=loaded]')
                && document.getAnimations().every((one) => one.playState !== 'running')"""
        )
        start, after = page.evaluate(
            """() => {
                const place = document.querySelectorAll('#wall a')[3];
                const left = () => place.getBoundingClientRect().left;
                const before = left();
                document.querySelector('[aria-label="Step closer"]').click();
                const loaded = !!place.querySelector('[data-picture=loaded]');
                return [before, loaded ? left() : null];
            }"""
        )
        assert after == pytest.approx(start, abs=1)
        closer(page).click()
        page.wait_for_function(
            "() => document.getAnimations().every((one) => one.playState !== 'running')"
        )
        assert page.evaluate(ROWS) == 2

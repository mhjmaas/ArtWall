"""Another name for the artist of a missing work that comes back with its file."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.adding import add, add_button, go_on, mark, wall_to_add_to
from pages.edit_form import box, button
from pages.known_pictures import describe, lose
from pages.same_artist import (
    BLUE_RAY,
    DAWN,
    SUNSET,
    artists_of,
    expect_line,
    type_artist,
)

RIJN, REMBRANDT = "Rembrandt van Rijn", "Rembrandt"


def test_a_missing_work_that_comes_back_can_have_the_same_artist(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    path = "Albums/Nested/Blue-Ray.png"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        for one in (path, "Albums/Dawn.jpg"):
            describe(page, one, artist=RIJN)
        add(page, lose(page, art_root, path))
        go_on(page)
        expect(box(page, "Artist")).to_have_value(RIJN)
        type_artist(page, REMBRANDT)
        expect_line(page, f"Same artist as {RIJN}?", "Yes, the same")
        button(page, "Yes, the same").click()
        expect_line(page, "All 2 works get this name in English.", "Undo")

        add_button(page).click()

        expect(page.get_by_text("It is back, in “Nested”")).to_be_visible()
        assert artists_of(page) == {
            SUNSET: None,
            DAWN: REMBRANDT,
            BLUE_RAY: REMBRANDT,
        }

"""Browser coverage for the way between the wall and the pages that take its place: the
art steps aside and comes back from the sides."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.edit_move import wait_until_still
from pages.page_turns import MOVING, arrived, turns, wait_for_turn, watch_turns
from pages.setup import part_button, parts_menu, title
from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import curator_link, open_menu
from support.folder_walls import DESKTOP, PHONE
from support.numbered_walls import numbered_wall, wait_for_detail, wait_for_zoom

# Where the pages have room for the logo in the corner, as the wall has at its start.
WIDE = {"width": 1720, "height": 900}
MIDDLE_ON_SCREEN = """(link) => {
    const { left, width } = link.getBoundingClientRect();
    return left + width / 2 > 0 && left + width / 2 < window.innerWidth;
}"""


def open_settings(page: Page) -> None:
    open_menu(page).get_by_role("link", name="Settings").click()


def open_curator(page: Page) -> None:
    open_menu(page)
    curator_link(page).click()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
@pytest.mark.parametrize(
    ("opens", "path", "labels"),
    [
        (open_settings, "/setup", ".setup-main"),
        (open_curator, "/curator", ".curator-main"),
    ],
    ids=["settings", "curator"],
)
def test_the_art_steps_aside_and_comes_back(
    browser: Browser,
    tmp_path: Path,
    screen: dict[str, int],
    opens,
    path: str,
    labels: str,
) -> None:
    """Also by the browser's own ways back and forward."""
    with numbered_wall(browser, tmp_path, 40, viewport=screen, **MOVING) as page:
        watch_turns(page)
        opens(page)
        way_back = page.get_by_role("link", name="Back to the wall")
        way_back.wait_for()
        [opened] = turns(page, 1)
        assert urlsplit(page.url).path.startswith(path)
        assert opened["aside"]
        assert arrived(page, labels)
        if screen == DESKTOP:
            # To both sides, each to its own.
            assert min(opened["aside"]) < 0 < max(opened["aside"])

        way_back.click()
        wait_for_artwork(page)
        closed = turns(page, 2)[-1]
        assert urlsplit(page.url).path == "/"
        assert closed["sunk"] == 1
        assert len(closed["coming"]) == len(opened["aside"])

        page.go_forward()
        way_back.wait_for()
        wait_for_turn(page, 3)
        page.go_back()
        wait_for_artwork(page)
        assert [turn["kind"] for turn in turns(page, 4)] == ["turn"] * 4


def test_what_comes_can_be_pressed_on_its_way(browser: Browser, tmp_path: Path) -> None:
    with numbered_wall(browser, tmp_path, 40, viewport=DESKTOP, **MOVING) as page:
        watch_turns(page)
        open_settings(page)
        wait_for_turn(page)
        # Forced, or Playwright waits until it stands still.
        part_button(page, "Your Frames").click(force=True)
        expect(title(page)).to_have_text("Your Frame")
        page.get_by_role("link", name="Back to the wall").click()
        wait_for_turn(page, 2)
        coming = artwork_link(page, "Piece 004")
        page.wait_for_function(MIDDLE_ON_SCREEN, arg=coming.element_handle())
        coming.click(force=True)
        wait_for_detail(page, "Piece 004")


def test_the_logo_stays_where_the_page_has_it_too(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 40, viewport=WIDE, **MOVING) as page:
        watch_turns(page)
        open_curator(page)
        page.get_by_role("heading", name="The Curator has no model yet").wait_for()
        turns(page, 1)
        expect(page.locator(".logo-corner")).to_be_visible()
        assert not arrived(page, ".logo-corner")
        page.keyboard.press("Escape")
        wait_for_artwork(page)
        assert "logo" not in turns(page, 2)[-1]["painted"]


def test_two_presses_open_and_leave_once(browser: Browser, tmp_path: Path) -> None:
    """The page changes a moment after the press, because the browser takes a picture."""
    twice = "(link) => { link.click(); link.click(); }"
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        entries = page.evaluate("history.length")
        open_menu(page).get_by_role("link", name="Settings").evaluate(twice)
        parts_menu(page).wait_for()
        assert page.evaluate("history.length") == entries + 1

        # At its own address, the way out is no way back in the history.
        page.goto("/setup")
        entries = page.evaluate("history.length")
        page.get_by_role("link", name="Back to the wall").evaluate(twice)
        wait_for_artwork(page)
        assert page.evaluate("history.length") == entries + 1


def test_the_first_part_does_not_glide_from_where_the_page_rose(
    browser: Browser, tmp_path: Path
) -> None:
    """The label came up with the page, which is no other place for it."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        open_settings(page)
        parts_menu(page).wait_for()
        page.wait_for_function(
            "document.getAnimations().every((one) => one.playState !== 'running')"
        )
        page.evaluate(
            """() => {
                window.tops = [];
                const animate = Element.prototype.animate;
                Element.prototype.animate = function (frames, options) {
                    if (this.matches('.setup-card')) tops.push(frames.top[0]);
                    return animate.call(this, frames, options);
                };
            }"""
        )
        part_button(page, "Styles, tags and collections").click()
        expect(title(page)).to_have_text("What your art is sorted into")
        page.wait_for_function("tops.length > 0")
        assert set(page.evaluate("tops")) == {"0px"}


def test_an_artwork_waits_at_the_side_behind_settings(
    browser: Browser, tmp_path: Path
) -> None:
    """It does not close, so it does not recede, and it comes back from there."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        artwork_link(page, "Piece 003").click()
        wait_for_detail(page, "Piece 003")
        wait_for_zoom(page)
        page.get_by_role("button", name="Send to Frame").click()
        connect = page.get_by_role("button", name="Connect your Frame")
        connect.wait_for()
        wait_until_still(page)
        watch_turns(page)

        connect.click()
        page.get_by_role("link", name="Back to the artwork").wait_for()
        [opened] = turns(page, 1)
        # The artworks before and after it go too.
        assert (len(opened["aside"]), opened["closed"], opened["sunk"]) == (3, 0, 1)

        page.get_by_role("link", name="Back to the artwork").click()
        connect.wait_for()
        assert len(turns(page, 2)[-1]["coming"]) == 3
        assert arrived(page, ".detail-side")
        assert not arrived(page, ".detail-picture")


def test_forward_to_an_artwork_brings_it_closer(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        artwork_link(page, "Piece 003").click()
        wait_for_detail(page, "Piece 003")
        wait_for_zoom(page)
        page.go_back()
        wait_for_artwork(page)
        wait_for_zoom(page)
        watch_turns(page)
        page.go_forward()
        wait_for_detail(page, "Piece 003")
        assert turns(page, 1)[0]["aside"]
        assert arrived(page, ".detail-picture")


def test_an_untouched_form_leaves_for_the_wall_with_its_artwork(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        artwork_link(page, "Piece 003").click()
        wait_for_detail(page, "Piece 003")
        wait_for_zoom(page)
        page.get_by_role("button", name="Edit", exact=True).click()
        page.locator(".edit-form").wait_for()
        wait_until_still(page)
        watch_turns(page)
        page.go_back()
        wait_for_artwork(page)
        [left] = turns(page, 1)
        assert (left["kind"], left["closed"]) == ("turn", 1)
        assert left["coming"]


def test_an_artwork_that_is_not_on_the_wall_recedes_at_once(
    browser: Browser, tmp_path: Path
) -> None:
    """The page does not hold still to look for its place there."""
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP, **MOVING) as page:
        href = artwork_link(page, "Piece 003").get_attribute("href")
        page.goto(f"{href}?q=Piece+004")
        wait_for_detail(page, "Piece 003")
        watch_turns(page)
        page.keyboard.press("Escape")
        artwork_link(page, "Piece 004").wait_for()
        assert turns(page, 1)[0]["kind"] == "zoom"
        assert page.url.endswith("/?q=Piece+004")


def test_reduced_motion_changes_the_page_at_once(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 12, viewport=DESKTOP) as page:
        watch_turns(page)
        open_settings(page)
        parts_menu(page).wait_for()
        page.keyboard.press("Escape")
        wait_for_artwork(page)
        assert turns(page, 0) == []
        assert page.locator("[data-arrives]").count() == 0

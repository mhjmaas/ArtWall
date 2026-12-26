"""Browser coverage for the place on the wall that is kept for the next visit."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.filter_drawer import open_filters
from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import group_choice, menu, open_menu
from pages.wall_place import FIRST_VISIBLE, expect_anchor, scroll_to
from support.files import make_image
from support.folder_walls import DESKTOP, PHONE, SMALL_PHONE
from support.numbered_walls import numbered_wall

KEY = "artwall-place"
KEPT = f"localStorage.getItem('{KEY}') !== null"
FORGOTTEN = f"localStorage.getItem('{KEY}') === null"


def visit_again(page: Page, path: str = "/") -> None:
    """Open Artwall as after closing the browser: without its history."""
    page.goto("about:blank")
    page.goto(path, wait_until="domcontentloaded")
    wait_for_artwork(page)


def leave_at(page: Page, x: int) -> list[Any]:
    """Scroll the wall, and wait until its place is kept."""
    first = scroll_to(page, x)
    page.wait_for_function(KEPT)
    return first


def expect_start(page: Page) -> None:
    expect(artwork_link(page, "Piece 000")).to_be_in_viewport()
    page.wait_for_function("document.querySelector('.wall-scroller').scrollLeft === 0")


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_next_visit_goes_on_where_the_last_one_was(
    browser: Browser, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """Also when new art hangs before that place meanwhile."""
    with numbered_wall(browser, tmp_path, 200, viewport=viewport) as page:
        first = leave_at(page, 2600)
        visit_again(page)
        expect_anchor(page, first)

        page.goto("about:blank")
        for index in range(70):
            make_image(tmp_path / "art" / f"A_{index:02d}.png", (index, 1, 2))
        page.goto("/", wait_until="domcontentloaded")
        page.get_by_placeholder("Search 270 works").wait_for()
        expect_anchor(page, first)


def test_the_wall_opens_near_a_place_whose_artwork_is_gone(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 200) as page:
        title, _ = leave_at(page, 2600)
        number = int(title.split()[1])
        (tmp_path / "art" / f"Piece_{number:03d}.png").unlink()
        page.get_by_placeholder("Search 199 works").wait_for()
        visit_again(page)
        page.wait_for_function(
            f"(title) => ({FIRST_VISIBLE})()[0] === title",
            arg=f"Piece {number + 1:03d}",
        )


def test_a_search_leaves_the_place_alone(browser: Browser, tmp_path: Path) -> None:
    """Neither going along what it found nor clearing it is where the user was."""
    with numbered_wall(browser, tmp_path, 200) as page:
        first = leave_at(page, 2600)
        visit_again(page, "/?q=piece")
        expect_start(page)
        scroll_to(page, 900)
        open_filters(page)
        page.get_by_role("searchbox", name="Search artwork").fill("")
        page.wait_for_function("location.search === ''")
        expect_start(page)
        visit_again(page)
        expect_anchor(page, first)


def test_the_start_and_other_groups_forget_the_place(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 200, viewport=DESKTOP) as page:
        leave_at(page, 2600)
        page.get_by_role("button", name="Artwall, back to the start").click()
        page.wait_for_function(FORGOTTEN)
        visit_again(page)
        expect_start(page)

        leave_at(page, 2600)
        open_menu(page)
        group_choice(page, "Year").check()
        page.wait_for_function(FORGOTTEN)
        visit_again(page)
        expect_start(page)


@pytest.mark.parametrize("viewport", [PHONE, SMALL_PHONE], ids=["phone", "small"])
def test_a_phone_goes_back_to_the_start_from_the_menu(
    browser: Browser, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """Its ledge has no logo. At the start there is nothing to go back to."""
    with numbered_wall(browser, tmp_path, 200, viewport=viewport) as page:
        back = menu(page).get_by_role("button", name="Back to the start")
        open_menu(page)
        expect(back).to_have_count(0)
        page.keyboard.press("Escape")

        leave_at(page, 2600)
        open_menu(page)
        # All of the menu still shows at once.
        assert menu(page).evaluate("menu => menu.scrollHeight <= menu.clientHeight")
        back.click()
        expect(menu(page)).to_have_count(0)
        expect_start(page)
        page.wait_for_function(FORGOTTEN)


@pytest.mark.parametrize(
    "stored",
    [
        "{",
        "[]",
        '{"group": "folder", "anchor": {"position": "9"}}',
        # The wall was grouped by something else then.
        '{"group": "year", "anchor": {"position": 90, "fraction": 0, "keptAt": null}}',
    ],
)
def test_a_place_that_makes_no_sense_opens_the_start(
    browser: Browser, tmp_path: Path, stored: str
) -> None:
    with numbered_wall(browser, tmp_path, 100) as page:
        page.evaluate(
            "([key, value]) => localStorage.setItem(key, value)", [KEY, stored]
        )
        visit_again(page)
        expect_start(page)


def test_a_place_past_the_end_opens_the_end(browser: Browser, tmp_path: Path) -> None:
    """Most of the art may be gone since the last visit."""
    with numbered_wall(browser, tmp_path, 100) as page:
        stored = """{"group": "folder", "anchor": {"artworkId": "gone",
            "position": 5000, "fraction": 0, "keptAt": null}}"""
        page.evaluate(
            "([key, value]) => localStorage.setItem(key, value)", [KEY, stored]
        )
        visit_again(page)
        expect(artwork_link(page, "Piece 099")).to_be_in_viewport(ratio=1)

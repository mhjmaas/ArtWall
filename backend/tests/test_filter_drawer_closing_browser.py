"""Browser coverage for the ways out of the filter drawer besides its Show button."""

from __future__ import annotations

from pathlib import Path

from filter_drawer import drawer, folder, open_filters, open_library, show
from folder_walls import PHONE
from numbered_walls import wait_for_detail
from playwright.sync_api import Browser, Locator, Page, expect

from support.browser import artwork_link, wait_for_titles

FOLDERS = {"A": 2, "B": 1}


def close_button(page: Page) -> Locator:
    """Return the drawer's own close button."""
    return drawer(page).get_by_role("button", name="Close filters")


def test_the_close_button_keeps_the_choices(browser: Browser, tmp_path: Path) -> None:
    """It closes like Show does, also while a question takes the bar's place."""
    with open_library(browser, tmp_path, FOLDERS) as page:
        open_filters(page)
        folder(page, "B").check()
        expect(show(page)).to_have_text("Show 1 work")
        close_button(page).click()
        drawer(page).wait_for(state="detached")
        wait_for_titles(page, ["B 000"])
        assert page.evaluate("document.activeElement.textContent") == "Filters, 1 on"

        open_filters(page)
        drawer(page).get_by_role("button", name="Save as collection").click()
        expect(drawer(page).get_by_role("button", name="Save as collection")).to_have_count(
            0
        )
        close_button(page).click()
        drawer(page).wait_for(state="detached")


def test_a_click_on_the_wall_only_closes_the_drawer(
    browser: Browser, tmp_path: Path
) -> None:
    """The artwork under it opens with the next click, or the keyboard, as ever."""
    with open_library(browser, tmp_path, FOLDERS) as page:
        wait_for_titles(page, ["A 000", "A 001", "B 000"])
        open_filters(page)
        artwork_link(page, "A 000").click()
        drawer(page).wait_for(state="detached")
        assert "/artwork" not in page.url
        artwork_link(page, "A 000").click()
        wait_for_detail(page, "A 000")
        page.go_back()
        wait_for_titles(page, ["A 000", "A 001", "B 000"])

        # Between the pictures too.
        open_filters(page)
        page.locator("#wall").click(position={"x": 4, "y": 4})
        drawer(page).wait_for(state="detached")

        open_filters(page)
        artwork_link(page, "A 001").focus()
        page.keyboard.press("Enter")
        wait_for_detail(page, "A 001")


def test_the_sheet_closes_from_its_corner(browser: Browser, tmp_path: Path) -> None:
    """On a phone the close button sits top right, above the tabs."""
    with open_library(browser, tmp_path, FOLDERS, PHONE) as page:
        sheet = open_filters(page)
        folder(page, "B").check()
        box = close_button(page).bounding_box()
        sheet_box = sheet.bounding_box()
        assert box is not None and sheet_box is not None
        assert box["x"] + box["width"] > PHONE["width"] - 12
        assert box["y"] - sheet_box["y"] < 24
        close_button(page).click()
        drawer(page).wait_for(state="detached")
        wait_for_titles(page, ["B 000"])

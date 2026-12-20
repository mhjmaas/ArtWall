"""Browser coverage for Back while the filters cover the wall, on a phone."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.filter_drawer import (
    close_filters,
    drawer,
    folder,
    open_filters,
    open_library,
    show,
)
from pages.wall import artwork_link, wait_for_titles
from support.folder_walls import PHONE, TABLET
from support.numbered_walls import wait_for_detail

FOLDERS = {"A": 2, "B": 1}
ALL = ["A 000", "A 001", "B 000"]


def entries(page: Page) -> int:
    """Return how many entries the history has."""
    count: int = page.evaluate("history.length")
    return count


def test_back_closes_the_sheet_and_keeps_the_choices(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall is under the sheet, and one more Back leaves it."""
    with open_library(browser, tmp_path, FOLDERS, PHONE, path="/?folder=A") as page:
        before = entries(page)
        open_filters(page)
        assert entries(page) == before + 1
        folder(page, "A").uncheck()
        folder(page, "B").check()
        expect(show(page)).to_have_text("Show 1 work")
        page.go_back()
        drawer(page).wait_for(state="detached")
        wait_for_titles(page, ["B 000"])
        page.wait_for_url("**/?folder=B")
        page.reload()
        wait_for_titles(page, ["B 000"])
        assert drawer(page).count() == 0

        page.go_forward()
        drawer(page).wait_for()
        expect(show(page)).to_have_text("Show 1 work")
        # Choices after going forward are kept as well.
        folder(page, "A").check()
        page.go_back()
        drawer(page).wait_for(state="detached")
        wait_for_titles(page, ALL)
        page.go_forward()
        folder(page, "A").uncheck()
        page.get_by_role("searchbox").fill("b")
        drawer(page).get_by_role("link", name="B 000").click()
        wait_for_detail(page, "B 000")
        page.go_back()
        open_filters(page)
        page.get_by_role("searchbox").fill("")
        # A reload keeps the sheet, and Back still closes it.
        page.reload()
        drawer(page).wait_for()
        page.go_back()
        drawer(page).wait_for(state="detached")
        wait_for_titles(page, ["B 000"])


def test_closing_the_sheet_leaves_no_entry_behind(
    browser: Browser, tmp_path: Path
) -> None:
    """Its button and Escape go back too, so Back then leaves the wall."""
    with open_library(browser, tmp_path, FOLDERS, PHONE, path="/?folder=A") as page:
        page.goto("/")
        wait_for_titles(page, ALL)
        open_filters(page)
        folder(page, "B").check()
        close_filters(page)
        page.get_by_role("searchbox").fill("b")
        drawer(page).wait_for()
        page.keyboard.press("Escape")
        drawer(page).wait_for(state="detached")
        page.wait_for_url("**/?q=b&folder=B")

        artwork_link(page, "B 000").click()
        wait_for_detail(page, "B 000")
        page.go_back()
        wait_for_titles(page, ["B 000"])
        assert drawer(page).count() == 0
        page.go_back()
        wait_for_titles(page, ["A 000", "A 001"])


def test_larger_screens_have_no_entry_for_the_drawer(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall stays in view there, so Back leaves it as before."""
    with open_library(browser, tmp_path, FOLDERS, TABLET) as page:
        before = entries(page)
        open_filters(page)
        folder(page, "B").check()
        wait_for_titles(page, ["B 000"])
        close_filters(page)
        assert entries(page) == before

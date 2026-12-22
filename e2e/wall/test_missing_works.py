"""Browser coverage for works that are missing: the line in the menu, and removing
them for good."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from pages.wall import wait_for_artwork, wait_for_titles
from pages.wall_menu import menu, menu_button, open_menu
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server

REMOVE = "Remove for good"
LANDSCAPE_PHONE = {"width": 844, "height": 390}


@contextmanager
def wall_that_misses_two(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open the wall after two of the three works were moved away."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        for name in ("Copy.jpg", "Sunset_One.jpg"):
            (art_root / "Albums" / name).rename(tmp_path / name)
        wait_for_titles(page, ["Blue Ray"])
        yield page


def ask_to_remove(page: Page) -> Locator:
    """Press the button in the open menu, and return the question that it asks."""
    menu(page).get_by_role("button", name=REMOVE).click()
    return page.get_by_role("alertdialog")


@pytest.mark.parametrize("screen", [DESKTOP, PHONE, LANDSCAPE_PHONE])
def test_the_menu_tells_what_is_missing_and_asks_before_removing_it(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with wall_that_misses_two(browser, art_root, tmp_path, screen) as page:
        panel = open_menu(page)
        expect(panel).to_contain_text("2 works are missing.")

        question = ask_to_remove(page)

        expect(question).to_contain_text("Remove 2 missing works for good?")
        expect(question).to_contain_text("This cannot be undone.")
        expect(question).to_be_in_viewport(ratio=1)
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]
        question.get_by_role("button", name=REMOVE).click()
        expect(panel).not_to_contain_text("missing")
        expect(panel).to_contain_text("1 work, checked")
        expect(panel.get_by_role("button", name="Rescan art")).to_be_focused()


def test_the_keyboard_goes_back_from_the_question_to_the_menu(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_that_misses_two(browser, art_root, tmp_path) as page:
        panel = open_menu(page)
        remove = panel.get_by_role("button", name=REMOVE)
        remove.focus()
        page.keyboard.press("Enter")
        question = page.get_by_role("alertdialog")
        expect(question.get_by_role("button", name="Keep them")).to_be_focused()

        page.keyboard.press("Escape")

        expect(question).to_have_count(0)
        expect(remove).to_be_focused()
        expect(panel).to_contain_text("2 works are missing.")
        page.keyboard.press("Escape")
        expect(panel).to_have_count(0)
        expect(menu_button(page)).to_be_focused()


def test_more_that_went_missing_since_the_question_are_not_removed(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The line follows the number, and the works that return leave it."""
    with wall_that_misses_two(browser, art_root, tmp_path) as page:
        panel = open_menu(page)
        question = ask_to_remove(page)
        (tmp_path / "Copy.jpg").rename(art_root / "Albums" / "Copy.jpg")
        expect(panel).to_contain_text("1 work is missing.")
        expect(question).to_contain_text("Remove 2 missing works for good?")

        question.get_by_role("button", name=REMOVE).click()

        expect(panel.get_by_role("alert")).to_have_text(
            "1 work is missing now, so nothing was removed."
        )
        (tmp_path / "Sunset_One.jpg").rename(art_root / "Albums" / "Sunset_One.jpg")
        expect(panel).not_to_contain_text("missing.")
        expect(panel.get_by_role("button", name=REMOVE)).to_have_count(0)

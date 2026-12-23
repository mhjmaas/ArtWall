"""Browser coverage for finishing the work in a card at its foot, on large screens."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.card_foot import foot, page_ledge, place_of, wait_until_asked_over_foot
from pages.detail import opened_artwork
from pages.edit_form import (
    KEYBOARD,
    box,
    button,
    count,
    form,
    open_form,
    question,
    text,
)
from pages.wall import wait_for_artwork
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.waiting import wait_until

ADD = "Add details"
LOW = {"width": 1280, "height": 660}


def test_the_form_is_saved_and_left_at_its_foot(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The ledge only leads back to the wall, and tells where the artwork hangs."""
    with opened_artwork(browser, art_root, tmp_path / "data", viewport=LOW) as page:
        open_form(page, ADD)
        inside = foot(page)
        expect(form(page).get_by_role("button", name="Save details")).to_be_visible()
        expect(inside.get_by_role("button")).to_have_text(["Cancel", "Save details"])
        expect(inside).to_contain_text("No changes yet")
        expect(page_ledge(page).get_by_role("button")).to_have_count(0)
        expect(page_ledge(page).get_by_role("link")).to_have_text(["Wall"])
        expect(page_ledge(page)).to_contain_text("2 of 3")

        # The form is higher than this window, and its foot stays where it is.
        before = place_of(inside)
        box(page, "Collections").focus()
        assert place_of(inside) == pytest.approx(before, abs=1)
        field = place_of(box(page, "Collections"))
        assert field["bottom"] <= before["y"] + 1
        card = place_of(form(page))
        assert before["bottom"] == pytest.approx(card["bottom"], abs=1)

        text(page, "Title").fill("Typed")
        expect(count(page)).to_have_text("1 change, not saved yet")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()


@pytest.mark.parametrize("screen", [PHONE, TABLET], ids=["phone", "tablet"])
def test_smaller_windows_keep_the_buttons_on_the_ledge(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """A window that becomes larger moves them, and what was typed stays."""
    data = tmp_path / "data"
    with opened_artwork(browser, art_root, data, viewport=screen) as page:
        open_form(page, ADD)
        text(page, "Title").fill("Typed")
        expect(foot(page)).to_have_count(0)
        names = ["Cancel", "Save details"]
        expect(page_ledge(page).get_by_role("button")).to_have_text(names)

        page.set_viewport_size(DESKTOP)
        expect(foot(page).get_by_role("button")).to_have_text(names)
        expect(text(page, "Title")).to_have_value("Typed")


def test_the_way_to_the_wall_asks_first(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It works again after going on with the form."""
    data = tmp_path / "data"
    with opened_artwork(browser, art_root, data, viewport=DESKTOP) as page:
        wall = page.get_by_role("link", name="Back to wall")
        open_form(page, ADD)
        text(page, "Title").fill("Typed")
        for _ in range(2):
            wall.click()
            expect(question(page)).to_be_visible()
            button(page, "Keep editing").click()
            expect(text(page, "Title")).to_have_value("Typed")
        wall.click()
        button(page, "Discard").click()
        wait_for_artwork(page)
        expect(form(page)).to_have_count(0)


def test_the_question_stands_over_the_foot(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A double click on Cancel does not answer it as well."""
    data = tmp_path / "data"
    with opened_artwork(browser, art_root, data, viewport=DESKTOP) as page:
        open_form(page, ADD)
        text(page, "Title").fill("Typed")
        button(page, "Cancel").dblclick()
        expect(question(page)).to_be_visible()
        expect(button(page, "Keep editing")).to_be_focused()
        expect(question(page).get_by_role("button")).to_have_text(
            ["Discard", "Keep editing"]
        )
        for size in (DESKTOP, LOW):
            page.set_viewport_size(size)
            wait_until_asked_over_foot(page)


def test_an_on_screen_keyboard_moves_the_foot_up(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A large tablet has both."""
    screen = {"width": 1366, "height": 1024}
    data = tmp_path / "data"
    with opened_artwork(browser, art_root, data, viewport=screen) as page:
        page.add_init_script(KEYBOARD)
        page.reload()
        open_form(page, ADD)
        text(page, "Title").fill("Typed")
        resting = place_of(foot(page))["bottom"]
        page.evaluate("showKeyboard(400)")
        wait_until(
            page,
            lambda: place_of(foot(page))["bottom"] <= screen["height"] - 400,
            "the foot above the keyboard",
        )

        # The question comes down with it.
        page.keyboard.press("Escape")
        wait_until_asked_over_foot(page)
        page.evaluate("showKeyboard(0)")
        wait_until(
            page,
            lambda: place_of(foot(page))["bottom"] == resting,
            "the foot back in its place",
        )
        wait_until_asked_over_foot(page)


@pytest.mark.parametrize("name", ["Tags", "Collections"])
def test_suggestions_open_clear_of_the_foot(
    browser: Browser, art_root: Path, tmp_path: Path, name: str
) -> None:
    """The last fields have no room below them, and Save would be hit instead."""
    data = tmp_path / "data"
    with opened_artwork(browser, art_root, data, viewport=DESKTOP) as page:
        open_form(page, ADD)
        box(page, name).press_sequentially("s")
        options = page.get_by_role("listbox", name="Suggestions")
        shown = place_of(options)
        assert shown["bottom"] <= place_of(foot(page))["y"]
        assert shown["y"] >= place_of(form(page))["y"]
        options.get_by_role("option").last.click()
        expect(form(page).get_by_role("button", name="Remove")).to_have_count(1)

"""Browser coverage for Settings itself: its cards that stand still, one level at a time
where there is no room for more, and where the focus goes."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.detail import opened_artwork
from pages.edit_form import KEYBOARD, button, text
from pages.setup import (
    cards_line,
    open_part,
    opened_setup,
    part_button,
    parts_menu,
    title,
    way_up,
)
from pages.sources import (
    ADD,
    CHICAGO,
    OVERVIEW,
    WIKIDATA,
    open_reading,
    open_source,
    opened_sources,
    row,
)
from pages.wall import wait_for_artwork
from pages.wall_menu import curator_link, open_menu
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.waiting import wait_until

PARTS = {
    "Folders": "What is in each folder",
    "Styles, tags and collections": "What your art is sorted into",
    "Metadata sources": OVERVIEW,
    "Your Frames": "Your Frame",
    "Curator’s model": "The Curator’s model",
    "Curator’s log": "Curator’s log",
    "Language": "Language",
    "Start over": "Start over",
}
SIZES = [
    DESKTOP,
    {"width": 1900, "height": 1080},
    {"width": 1024, "height": 768},
    {"width": 1280, "height": 560},
]


@pytest.mark.parametrize("screen", SIZES, ids=lambda size: f"{size['width']}")
def test_both_cards_hang_from_one_line_whatever_is_open(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        first = cards_line(page)
        above = first["ledge"]["top"]
        top = max(24, (above - 800) / 2)
        shown = []
        for part, heading in PARTS.items():
            open_part(page, part)
            expect(title(page)).to_have_text(heading)
            shown.append(cards_line(page))
        for source in (WIKIDATA, "Web search", ADD):
            open_part(page, "Metadata sources")
            row(page, source).click()
            way_up(page, "All sources").wait_for()
            shown.append(cards_line(page))
        for now in shown:
            menu, card = now["menu"], now["card"]
            assert menu == first["menu"]
            assert menu["top"] == card["top"] == pytest.approx(top, abs=0.5)
            # As high as the menu at least, and above the ledge where that fits.
            assert card["bottom"] >= menu["bottom"] - 0.5
            assert card["bottom"] <= max(above - top, menu["bottom"]) + 0.5
        scrolls = page.evaluate("document.documentElement.scrollHeight > innerHeight")
        assert scrolls == (first["menu"]["bottom"] > above - 24)


def test_a_part_scrolls_inside_its_card(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Between the way up and what finishes the work."""
    screen = {"width": 1024, "height": 768}
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        row(page, ADD).click()
        last = text(page, "Words to search for")
        expect(last).not_to_be_in_viewport()
        last.focus()
        expect(last).to_be_in_viewport(ratio=1)
        expect(way_up(page, "All sources")).to_be_in_viewport(ratio=1)
        expect(button(page, "Add source")).to_be_in_viewport(ratio=1)
        assert page.evaluate("window.scrollY") == 0


def test_an_on_screen_keyboard_moves_the_foot_up(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A large tablet has both. The line that the cards hang from stays."""
    screen = {"width": 1366, "height": 1024}
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        page.add_init_script(KEYBOARD)
        page.goto("/sources/new", wait_until="domcontentloaded")
        button(page, "Add source").wait_for()
        before = cards_line(page)
        page.evaluate("showKeyboard(400)")
        wait_until(
            page,
            lambda: cards_line(page)["ledge"]["bottom"] <= screen["height"] - 399,
            "the ledge above the keyboard",
        )
        now = cards_line(page)
        assert now["card"]["top"] == before["card"]["top"]
        assert now["card"]["bottom"] <= now["ledge"]["top"]
        expect(button(page, "Add source")).to_be_in_viewport(ratio=1)


@pytest.mark.parametrize("screen", [PHONE, TABLET], ids=["phone", "tablet"])
def test_smaller_windows_show_one_level_at_a_time(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        expect(parts_menu(page)).to_have_count(0)
        way_up(page, "Settings").click()
        expect(title(page)).to_have_count(0)
        expect(parts_menu(page).locator("[aria-current]")).to_have_count(0)
        expect(parts_menu(page).locator("svg")).to_have_count(len(PARTS))
        expect(part_button(page, "Folders")).to_be_focused()

        part_button(page, "Metadata sources").click()
        expect(parts_menu(page)).to_have_count(0)
        expect(title(page)).to_have_text(OVERVIEW)
        expect(title(page)).to_be_focused()
        row(page, "Wikipedia").click()
        up = way_up(page, "All sources")
        place = up.bounding_box()
        assert place and place["height"] >= 44
        assert page.evaluate("window.scrollY") == 0
        up.click()
        expect(row(page, "Wikipedia")).to_be_focused()
        expect(row(page, "Wikipedia")).to_be_in_viewport()
        # Back goes on from there, and not through what was left.
        page.go_back()
        expect(part_button(page, "Metadata sources")).to_be_focused()
        page.get_by_role("link", name="Back to the wall").click()
        wait_for_artwork(page)


def test_the_width_of_the_window_keeps_what_is_open(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """With what was typed, and the ways up and back."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        page.set_viewport_size(PHONE)
        expect(title(page)).to_have_text(PARTS["Folders"])
        page.set_viewport_size(DESKTOP)
        expect(parts_menu(page)).to_be_visible()
        open_part(page, "Metadata sources")
        open_reading(page, CHICAGO)
        text(page, "Name").fill("Typed")
        page.set_viewport_size(TABLET)
        expect(text(page, "Name")).to_have_value("Typed")
        expect(button(page, "Save source")).to_be_visible()
        page.set_viewport_size(DESKTOP)
        expect(text(page, "Name")).to_have_value("Typed")
        button(page, "Cancel").click()
        page.set_viewport_size(PHONE)
        way_up(page, "All sources").click()
        way_up(page, "Settings").click()
        expect(part_button(page, "Metadata sources")).to_be_focused()
        page.go_back()
        wait_for_artwork(page)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_settings_that_open_have_the_focus(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """On the title of what opened, wherever from. A page that loads takes none."""
    with opened_artwork(browser, art_root, tmp_path / "data", viewport=screen) as page:
        button(page, "Send to Frame").locator("visible=true").click()
        button(page, "Connect your Frame").click()
        expect(title(page)).to_have_text("Your Frame")
        expect(title(page)).to_be_focused()

        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page)
        curator_link(page).click()
        button(page, "Connect a model").click()
        expect(title(page)).to_have_text("The Curator’s model")
        expect(title(page)).to_be_focused()

        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page).get_by_role("link", name="Settings").click()
        opened = (
            parts_menu(page).get_by_role("heading", name="Settings")
            if screen == PHONE
            else title(page)
        )
        expect(opened).to_be_focused()

        page.reload()
        expect(opened).to_be_visible()
        expect(page.locator("body")).to_be_focused()


def test_the_focus_stays_in_the_menu_beside_the_parts(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """So that the keyboard can go on through them. A source takes it."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        part_button(page, "Folders").focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        expect(title(page)).to_have_text(PARTS["Styles, tags and collections"])
        expect(part_button(page, "Styles, tags")).to_be_focused()
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        expect(title(page)).to_have_text(OVERVIEW)
        expect(part_button(page, "Metadata sources")).to_be_focused()
        open_source(page, WIKIDATA)
        expect(title(page)).to_be_focused()

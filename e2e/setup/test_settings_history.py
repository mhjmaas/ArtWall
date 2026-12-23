"""Browser coverage for the ways through Settings and out of it: the browser's history,
its addresses, and the question about what is not saved yet."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.card_foot import page_ledge
from pages.edit_form import button, question, text
from pages.setup import (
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
    CLEVELAND,
    OVERVIEW,
    READING,
    REMOVE,
    WIKIDATA,
    fold,
    open_reading,
    open_source,
    opened_sources,
    row,
)
from pages.wall import wait_for_artwork
from support.folder_walls import DESKTOP, PHONE


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_ledge_leads_out_from_however_deep(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """To the same entry of the wall, with its filters."""
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        open_part(page, "Metadata sources")
        open_source(page, WIKIDATA)
        page.get_by_role("link", name="Back to the wall").click()
        wait_for_artwork(page)
        page.go_forward()
        expect(parts_menu(page).or_(title(page)).first).to_be_visible()


def test_back_and_forward_go_a_level_up_and_in(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Beside the menu, they do not go through every part that was looked at."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        for part in ("Curator’s log", "Your Frames", "Metadata sources"):
            open_part(page, part)
        open_source(page, WIKIDATA)
        assert page.url.endswith("/sources/wikidata")
        page.go_back()
        expect(title(page)).to_have_text(OVERVIEW)
        page.go_forward()
        expect(title(page)).to_have_text(WIKIDATA)

        # Another part takes the place of both.
        open_part(page, "Curator’s log")
        expect(title(page)).to_have_text("Curator’s log")
        page.go_forward()
        expect(title(page)).to_have_text(WIKIDATA)
        way_up(page, "All sources").click()
        expect(title(page)).to_have_text(OVERVIEW)
        page.go_back()
        wait_for_artwork(page)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_addresses_and_a_reload_keep_the_level_and_the_filters(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        page.goto("/?q=sunset", wait_until="domcontentloaded")
        wait_for_artwork(page)
        page.goto("/sources?q=sunset")
        expect(title(page)).to_have_text(OVERVIEW)
        open_source(page, CHICAGO)
        page.reload()
        expect(title(page)).to_have_text(CHICAGO)
        assert page.url.endswith("/sources/art-institute-of-chicago?q=sunset")
        way_up(page, "All sources").click()
        expect(title(page)).to_have_text(OVERVIEW)
        assert page.url.endswith("/sources?q=sunset")
        open_part(page, "Curator’s log")
        page.reload()
        expect(title(page)).to_have_text("Curator’s log")
        page.get_by_role("link", name="Back to the wall").click()
        wait_for_artwork(page)
        assert page.url.endswith("/?q=sunset")

        # What is not there leads to what is.
        page.goto("/sources/gone")
        expect(title(page)).to_have_text(OVERVIEW)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_escape_goes_one_level_up_and_then_out(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        open_part(page, "Metadata sources")
        open_source(page, WIKIDATA)
        text(page, "Words to search for").press("Escape")
        expect(title(page)).to_have_text(OVERVIEW)
        expect(row(page, WIKIDATA)).to_be_focused()
        page.keyboard.press("Escape")
        if screen == PHONE:
            expect(part_button(page, "Metadata sources")).to_be_focused()
            page.keyboard.press("Escape")
        wait_for_artwork(page)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_every_way_out_asks_about_unsaved_changes(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        open_part(page, "Metadata sources")
        open_reading(page, CHICAGO)
        name = text(page, "Name")
        name.fill("Typed")
        ways = {
            "up": lambda: way_up(page, "All sources").click(),
            "escape": lambda: name.press("Escape"),
            "back": lambda: page.evaluate("history.back()"),
        }
        if screen == PHONE:
            # The ledge has only what belongs to the changes there.
            expect(page_ledge(page).get_by_role("link")).to_have_count(0)
        else:
            out = page.get_by_role("link", name="Back to the wall")
            ways["ledge"] = out.click
            ways["part"] = lambda: part_button(page, "Your Frames").click()
            ways["same part"] = lambda: part_button(page, "Metadata sources").click()
        for leave in ways.values():
            leave()
            expect(question(page)).to_contain_text("1 unsaved change")
            button(page, "Keep editing").click()
            expect(question(page)).to_have_count(0)
            expect(name).to_have_value("Typed")
            expect(title(page)).to_have_text(CHICAGO)

        ends = {"ledge": None, "part": "Your Frame"}
        for way, leave in ways.items():
            leave()
            button(page, "Discard").click()
            if way == "ledge":
                wait_for_artwork(page)
                page.goto("/sources", wait_until="domcontentloaded")
            else:
                expect(title(page)).to_have_text(ends.get(way) or OVERVIEW)
                open_part(page, "Metadata sources")
            open_source(page, CHICAGO)
            fold(page, READING).click()
            expect(name).to_have_value(CHICAGO)
            name.fill("Typed")


def test_a_new_source_asks_only_once_something_is_typed(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        row(page, ADD).click()
        button(page, "Cancel").click()
        expect(title(page)).to_have_text(OVERVIEW)
        expect(row(page, ADD)).to_be_focused()
        row(page, ADD).click()
        text(page, "Name").fill("Typed")
        button(page, "Cancel").click()
        expect(question(page)).to_be_visible()
        button(page, "Discard").click()
        expect(title(page)).to_have_text(OVERVIEW)
        row(page, ADD).click()
        expect(text(page, "Name")).to_have_value("")


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_forward_to_a_removed_source_shows_the_overview_once(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """And the ways up and back from there are those of the overview."""
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        if screen == PHONE:
            way_up(page, "Settings").click()
        open_part(page, "Metadata sources")
        open_source(page, CLEVELAND)
        button(page, REMOVE).click()
        page.get_by_role("alertdialog").get_by_role("button", name="Remove").click()
        expect(title(page)).to_have_text(OVERVIEW)
        page.wait_for_url("**/sources")

        page.go_forward()
        page.wait_for_url("**/sources")
        expect(title(page)).to_have_text(OVERVIEW)
        if screen == PHONE:
            way_up(page, "Settings").click()
            expect(parts_menu(page)).to_be_visible()
            page.wait_for_url("**/setup")
        page.go_back()
        wait_for_artwork(page)

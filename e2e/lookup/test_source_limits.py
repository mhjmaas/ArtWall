"""Browser coverage for how often Artwall asks a source, and the extra header of one of
the user's own. Both are saved as they are made."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.controls import expect_own_look
from pages.edit_form import button, question, text
from pages.setup import title, way_up
from pages.sources import (
    CHICAGO,
    LIMITS,
    add_source,
    fold,
    open_reading,
    open_source,
    opened_sources,
    problems,
    receivers,
    report,
    stored_source,
)
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE
from support.waiting import wait_until

PER_MINUTE = "Requests per minute"
HEADER = "Extra header, if it asks for one"


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_limits_are_saved_by_leaving_them_and_restored(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """They start with what the source allows. Only an own source has a header."""
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        per_minute = text(page, PER_MINUTE)
        at_once = page.get_by_role("combobox", name="At the same time")
        open_source(page, "The Met")
        expect(fold(page, LIMITS)).to_have_attribute("aria-expanded", "false")
        expect(per_minute).to_have_count(0)
        fold(page, LIMITS).click()
        expect(per_minute).to_have_value("4800")
        expect(at_once).to_have_value("1")
        expect_own_look(at_once)
        expect(page.get_by_text("The Met allows 80 a second.")).to_be_visible()
        expect(text(page, HEADER)).to_have_count(0)

        per_minute.fill("100")
        with page.expect_response("**/api/sources/the-met"):
            per_minute.press("Tab")
        with page.expect_response("**/api/sources/the-met"):
            at_once.select_option("2")
        expect(button(page, "Save source")).to_have_count(0)
        met = stored_source(page, "The Met")
        assert (met["per_minute"], met["at_once"]) == (100, 2)

        # One that is not accepted stays, and does not hold up the others.
        per_minute.fill("0")
        per_minute.press("Enter")
        expect(problems(page)).to_have_text("Enter a number from 1 to 6,000.")
        expect(per_minute).to_have_value("0")
        with page.expect_response("**/api/sources/the-met"):
            at_once.select_option("3")
        expect(per_minute).to_have_value("0")
        met = stored_source(page, "The Met")
        assert (met["per_minute"], met["at_once"]) == (100, 3)

        button(page, "Restore the defaults").click()
        expect(per_minute).to_have_value("4800")
        expect(at_once).to_have_value("1")
        expect(problems(page)).to_have_count(0)
        # Leaving the number that is not accepted is answered before this.
        wait_until(
            page,
            lambda: stored_source(page, "The Met")["per_minute"] == 4800,
            "the defaults to be stored",
        )


def test_a_limit_leaves_a_half_typed_address_alone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It neither saves it nor drops it."""
    with opened_sources(browser, art_root, tmp_path) as page:
        before = stored_source(page, CHICAGO)["search_address"]
        open_reading(page, CHICAGO)
        address = text(page, "Search address")
        address.fill("https://half")
        fold(page, LIMITS).click()
        text(page, PER_MINUTE).fill("30")
        with page.expect_response("**/api/sources/art-institute-of-chicago"):
            text(page, PER_MINUTE).press("Enter")
        chicago = stored_source(page, CHICAGO)
        assert (chicago["per_minute"], chicago["search_address"]) == (30, before)
        expect(address).to_have_value("https://half")
        expect(button(page, "Save source")).to_be_visible()

        # And saving the address keeps the limit.
        address.fill("https://museum.example/?q={query}")
        button(page, "Save source").click()
        expect(button(page, "Save source")).to_have_count(0)
        saved = "https://museum.example/?q={query}"
        wait_until(
            page,
            lambda: stored_source(page, CHICAGO)["search_address"] == saved,
            "the address to be stored",
        )
        assert stored_source(page, CHICAGO)["per_minute"] == 30


@pytest.mark.parametrize("way", ["escape", "back"])
def test_a_limit_is_saved_when_its_level_is_left(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        open_source(page, "The Met")
        fold(page, LIMITS).click()
        text(page, PER_MINUTE).fill("120")
        if way == "escape":
            page.keyboard.press("Escape")
        else:
            page.go_back()
        expect(title(page)).to_have_text("Where details come from")
        expect(question(page)).to_have_count(0)
        wait_until(
            page,
            lambda: stored_source(page, "The Met")["per_minute"] == 120,
            "the limit to be stored",
        )


def test_extra_header_is_saved_as_a_pair_and_receives_the_contact(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Going from its name to its value is not leaving it yet."""
    with opened_sources(browser, art_root, tmp_path) as page:
        add_source(page, museum)
        open_source(page, "Museum")
        fold(page, LIMITS).click()
        expect(text(page, PER_MINUTE)).to_have_value("60")
        expect(
            page.get_by_text("Artwall does not know this source’s limit")
        ).to_be_visible()
        text(page, HEADER).fill("From")
        text(page, HEADER).press("Tab")
        value = text(page, "Its value")
        expect(value).to_be_focused()
        expect(value).to_have_attribute("placeholder", "Artwall ({contact})")
        expect(problems(page)).to_have_count(0)
        value.fill("Artwall ({contact})")
        with page.expect_response("**/api/sources/*"):
            value.press("Tab")

        button(page, "Test source").click()
        expect(report(page)).to_contain_text("It works.")
        assert museum.requests[-1]["headers"]["from"] == (
            "Artwall (https://github.com/mhjmaas/ArtWall)"
        )
        way_up(page, "All sources").click()
        page.get_by_role("button", name="Your contact address").click()
        expect(receivers(page)).to_have_text(
            "Wikidata, Art Institute of Chicago, Wikipedia and Museum."
        )

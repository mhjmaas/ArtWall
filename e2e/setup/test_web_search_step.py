"""Browser coverage for web search in the first-time setup, and in what the setup sums
up."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.curator_model import connect_seeing
from pages.first_setup import (
    first_visit,
    first_visit_with_a_model,
    go_to,
    heading,
    press,
    step_count,
    summary_row,
)
from pages.setup import part_button
from pages.web_search import key_field, web_box, web_choice, web_switch
from support.fake_source import Museum
from support.fake_tavily import KEY, Tavily
from support.folder_walls import DESKTOP, PHONE

ASKED = "Where do details come from?"


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_adding_web_search_with_a_model(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    tavily: Tavily,
    screen: dict[str, int],
) -> None:
    with first_visit_with_a_model(
        browser, art_root, tmp_path / "data", museum, screen, tavily.base
    ) as (page, fake):
        connect_seeing(page, fake)
        go_to(page, "sources")
        expect(step_count(page)).to_have_text("Step 4 of 6")
        row = web_choice(page)
        expect(row).to_contain_text("Web search")
        expect(row).to_contain_text(
            "For works that no source has, such as sketches. Off until you add it"
        )
        page.get_by_role("button", name="Add web search").click()
        expect(web_box(page)).to_contain_text("No key yet")
        # The limits and the test are only among the metadata sources.
        expect(page.get_by_text("How much it may search")).to_have_count(0)
        expect(page.get_by_text("Try it")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth") <= screen["width"]

        key_field(page).fill(KEY)
        key_field(page).press("Enter")
        expect(web_box(page)).to_contain_text("Your key works")
        expect(web_switch(page)).to_be_checked()
        expect(row).to_contain_text("For works that no source has. Uses Tavily")

        page.reload(wait_until="domcontentloaded")
        expect(web_switch(page)).to_be_checked()
        press(page, "Next")
        press(page, "Back")
        expect(web_switch(page)).to_be_checked()

        go_to(page, "ready")
        expect(summary_row(page, "Sources")).to_contain_text("Museum, web search")
        page.goto("/setup", wait_until="domcontentloaded")
        expect(part_button(page, "Metadata sources")).to_contain_text(
            "1 in use, and web search"
        )


def test_a_key_is_stored_when_the_step_is_left_right_away(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    tavily: Tavily,
) -> None:
    with first_visit_with_a_model(
        browser, art_root, tmp_path / "data", museum, tavily=tavily.base
    ) as (page, fake):
        connect_seeing(page, fake)
        go_to(page, "sources")
        page.get_by_role("button", name="Add web search").click()
        key_field(page).fill(KEY)
        with page.expect_response("**/api/web-search/connection"):
            press(page, "Next")
        press(page, "Back")
        expect(web_switch(page)).to_be_checked()


def test_nothing_about_it_is_required(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        connect_seeing(page, fake)
        go_to(page, "sources")
        page.get_by_role("button", name="Add web search").click()
        press(page, "Next")
        expect(heading(page)).to_have_text("How do you want to sort it?")
        press(page, "Next")
        expect(summary_row(page, "Sources")).not_to_contain_text("web search")


def test_without_a_model_the_step_does_not_mention_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        go_to(page, "sources")
        expect(heading(page)).to_have_text(ASKED)
        expect(page.get_by_role("switch", name="Use Wikidata")).to_be_visible()
        expect(page.get_by_text("web search", exact=False)).to_have_count(0)

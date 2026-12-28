"""Browser coverage for names and sentences that the lists do not accept."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from pages.lists import entries, field, name_of, opened_lists, show
from pages.proposal import ASK, lists_with_a_model, row
from support.folder_walls import DESKTOP, PHONE

LONG = "x" * 101
TOO_LONG = "Use at most 100 characters."


def expect_refused(page: Page, wrong: Locator, text: str, problem: str) -> None:
    """Expect a field to keep what was typed, with only its own problem."""
    expect(wrong).to_have_accessible_description(problem)
    expect(wrong).to_have_attribute("aria-invalid", "true")
    expect(wrong).to_have_value(text)
    expect(page.get_by_role("alert")).to_have_text(problem)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_a_name_to_add_stays_until_it_is_corrected(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data", screen) as page:
        add = page.get_by_role("textbox", name="Add a style")
        add.fill(LONG)
        add.press("Enter")
        expect_refused(page, add, LONG, TOO_LONG)

        # Another list has a field of its own.
        show(page, "Tags")
        expect(page.get_by_role("textbox", name="Add a tag")).to_have_value("")
        show(page, "Styles")
        expect_refused(page, add, LONG, TOO_LONG)

        add.fill("Tonalism")
        expect(page.get_by_role("alert")).to_have_count(0)
        expect(add).to_have_attribute("aria-invalid", "false")
        add.press("Enter")
        expect(name_of(page, "Styles", "Tonalism")).to_be_visible()
        expect(add).to_have_value("")


def test_an_entry_keeps_a_name_and_a_sentence_that_are_refused(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Each with its own problem, also after looking at another entry."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        name, about = field(page, "Name"), field(page, "What belongs here")
        name.fill(LONG)
        name.press("Enter")
        expect_refused(page, name, LONG, TOO_LONG)
        name_of(page, "Styles", "Cubism").click()
        expect(name).to_have_value("Cubism")
        expect(name).to_have_attribute("aria-invalid", "false")
        name_of(page, "Styles", "Abstract").click()
        expect_refused(page, name, LONG, TOO_LONG)
        name.press("Escape")
        expect(name).to_have_value("Abstract")
        expect(page.get_by_role("alert")).to_have_count(0)

        sentence = "y" * 2_001
        about.fill(sentence)
        about.blur()
        expect_refused(page, about, sentence, "Use at most 2,000 characters.")
        about.fill("Shapes and colours.")
        about.blur()
        expect(page.get_by_role("alert")).to_have_count(0)
        expect(page.locator(".lists-columns")).to_have_attribute("aria-busy", "false")
        assert entries(page, "Styles")["Abstract"]["description"] == (
            "Shapes and colours."
        )


def test_what_no_field_tells_stands_below(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """And the name is not lost."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        page.route("**/api/lists/styles", lambda route: route.fulfill(status=500))
        add = page.get_by_role("textbox", name="Add a style")
        add.fill("Tonalism")
        add.press("Enter")
        expect(page.get_by_role("alert")).to_have_text(
            "The change could not be saved. Request failed (500)"
        )
        expect(add).to_have_value("Tonalism")
        expect(add).to_have_attribute("aria-invalid", "false")


def test_a_suggested_entry_opens_with_what_is_wrong(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also when another list shows, and one before it is not kept."""
    with lists_with_a_model(browser, art_root, tmp_path / "data") as (page, _):
        page.get_by_role("button", name=ASK).click()
        row(page, "Tonalism").get_by_role("button", name="Edit").click()
        field(page, "Name").fill(LONG)
        row(page, "Impressionism").get_by_role("checkbox").uncheck()
        page.get_by_role("group", name="Suggested lists").get_by_role(
            "button", name="Tags"
        ).click()
        use = page.get_by_role("button", name="Use these lists")
        use.click()

        expect_refused(page, field(page, "Name"), LONG, TOO_LONG)
        expect(field(page, "Name")).to_be_focused()
        field(page, "Name").fill("Tonalism")
        expect(page.get_by_role("alert")).to_have_count(0)
        use.click()
        expect(page.get_by_role("alertdialog")).to_contain_text("Use these lists?")

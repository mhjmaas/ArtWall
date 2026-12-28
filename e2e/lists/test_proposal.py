"""Browser coverage for the Curator's suggestion of the styles, tags, and
collections."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.language import speak
from pages.lists import entries, name_of, names, opened_lists, question, show
from pages.proposal import (
    ASK,
    left_out,
    lists_with_a_model,
    row,
    show_suggested,
    suggested,
)
from support.folder_walls import DESKTOP, PHONE, TABLET


def test_after_a_switch_the_suggestion_is_marked_as_in_its_own_language(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """For a screen reader, also in the fields, until the user types there."""
    with lists_with_a_model(browser, art_root, tmp_path / "data") as (page, _):
        page.get_by_role("button", name=ASK).click()
        row(page, "Tonalism").get_by_role("button", name="Edit").click()

        speak(page, "nl")

        name = page.get_by_role("textbox", name="Naam", exact=True)
        about = page.get_by_role("textbox", name="Wat hier hoort")
        expect(name).to_have_attribute("lang", "en")
        expect(about).to_have_attribute("lang", "en")
        expect(left_out(page, "en")).to_contain_text("Cubism")
        name.fill("Tonalisme")
        about.fill("Zachte kleuren.")
        expect(name).not_to_have_attribute("lang", "en")
        expect(about).not_to_have_attribute("lang", "en")


def test_without_a_model_the_curator_is_not_offered(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        expect(page.get_by_role("button", name="Styles", exact=True)).to_be_visible()
        expect(page.get_by_role("button", name=ASK)).to_have_count(0)


def test_the_curator_suggests_lists_that_the_user_looks_through_and_uses(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with lists_with_a_model(browser, art_root, tmp_path / "data") as (page, _):
        expect(
            page.get_by_text("Your model can suggest lists that fit your art.")
        ).to_be_visible()
        page.get_by_role("button", name=ASK).click()

        expect(
            page.get_by_role("heading", name="The Curator’s suggestion")
        ).to_be_visible()
        expect(
            page.get_by_text(
                "2 styles, 1 tag and 1 collection, from 2 of your 2 folders."
                " Remove what you do not want."
            )
        ).to_be_visible()
        expect(suggested(page)).to_have_count(2)
        expect(row(page, "Impressionism")).to_contain_text("Starter")
        expect(row(page, "Impressionism")).to_contain_text(
            "From the folder Albums, 2 works"
        )
        expect(row(page, "Tonalism")).to_contain_text("New")
        expect(page.get_by_text("Left out from the starter lists:")).to_contain_text(
            "Cubism"
        )

        row(page, "Tonalism").get_by_role("checkbox").uncheck()
        page.get_by_role("button", name="Put them back").click()
        expect(page.get_by_text("Put back:")).to_contain_text("Cubism")
        show_suggested(page, "Collections")
        row(page, "Warm evenings").get_by_role("button", name="Edit").click()
        page.get_by_role("textbox", name="Name", exact=True).fill("Quiet evenings")
        page.get_by_role("textbox", name="What belongs here").fill("Dusk, calm.")
        show_suggested(page, "Tags")
        expect(page.get_by_text("Collections never come from")).to_have_count(0)
        page.get_by_role("button", name="Use these lists").click()

        expect(question(page)).to_contain_text("Use these lists?")
        expect(question(page)).to_contain_text("This cannot be undone.")
        question(page).get_by_role("button", name="Use them").click()

        expect(
            page.get_by_role("heading", name="The Curator’s suggestion")
        ).to_have_count(0)
        styles = entries(page, "Styles")
        assert "Impressionism" in styles
        assert "Cubism" in styles
        assert "Tonalism" not in styles
        tags = entries(page, "Tags")
        assert "evening" in tags
        assert "portrait" not in tags
        collections = entries(page, "Collections")
        assert collections["Quiet evenings"]["description"] == "Dusk, calm."
        show(page, "Collections")
        expect(page.get_by_role("list", name="Collections")).to_contain_text(
            "Quiet evenings"
        )


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_while_it_works_the_page_tells_how_far_it_is_and_it_can_be_stopped(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with lists_with_a_model(
        browser, art_root, tmp_path / "data", screen, hold_before=1
    ) as (page, _):
        page.get_by_role("button", name=ASK).click()

        expect(
            page.get_by_role("heading", name="The Curator is studying your art")
        ).to_be_visible()
        expect(page.get_by_role("status").filter(has_text="Looked at")).to_have_text(
            re.compile(
                r"Looked at 2 of 2 folders.*3 works looked at, in folders that"
                r" hold 100% of your art"
            )
        )
        expect(page.get_by_role("list", name="Latest steps")).to_contain_text(
            "Found 3 works"
        )
        page.get_by_role("button", name="Stop, and keep the lists").click()

        expect(
            page.get_by_text("Stopped. Your lists stay as they are.")
        ).to_be_visible()
        expect(page.get_by_role("button", name=ASK)).to_be_visible()
        assert "Tonalism" not in entries(page, "Styles")


def test_later_it_only_suggests_what_the_lists_lack(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Each suggestion waits until the user adds or dismisses it."""
    with lists_with_a_model(browser, art_root, tmp_path / "data", TABLET) as (
        page,
        _,
    ):
        page.get_by_role("button", name=ASK).click()
        row(page, "Tonalism").get_by_role("checkbox").uncheck()
        show_suggested(page, "Tags")
        row(page, "evening").get_by_role("checkbox").uncheck()
        page.get_by_role("button", name="Use these lists").click()
        question(page).get_by_role("button", name="Use them").click()
        expect(page.get_by_role("button", name=ASK)).to_be_visible()

        page.get_by_role("button", name=ASK).click()

        expect(page.get_by_text("The Curator has 2 suggestions.")).to_be_visible()
        hints = page.get_by_role("list", name="The Curator’s suggestions")
        expect(hints).to_contain_text("The Curator suggests a style: Tonalism.")
        expect(hints).to_contain_text("Misty sunsets in Albums")
        hints.get_by_role("button", name="Add it").click()
        expect(name_of(page, "Styles", "Tonalism")).to_be_visible()
        expect(hints).to_have_count(0)
        show(page, "Tags")
        expect(hints).to_contain_text("The Curator suggests a tag: evening.")
        hints.get_by_role("button", name="No, thanks").click()
        expect(hints).to_have_count(0)
        assert "evening" not in entries(page, "Tags")
        page.reload()
        # The page stays at the lists.
        names(page, "Styles").wait_for()
        show(page, "Tags")
        expect(page.get_by_text("No tags yet.")).to_be_visible()
        expect(hints).to_have_count(0)


def test_on_a_phone_the_suggestion_can_be_looked_through_and_put_aside(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with lists_with_a_model(browser, art_root, tmp_path / "data", PHONE) as (
        page,
        _,
    ):
        before = entries(page, "Styles")
        page.get_by_role("button", name=ASK).click()
        keep = row(page, "Tonalism").get_by_role("checkbox")
        keep.focus()
        page.keyboard.press("Space")
        expect(keep).not_to_be_checked()
        expect(page.get_by_text("1 style, 1 tag and 1 collection")).to_be_visible()

        page.get_by_role("button", name="Use these lists").click()
        expect(question(page).get_by_role("button", name="Cancel")).to_be_focused()
        page.keyboard.press("Escape")
        expect(question(page)).to_have_count(0)
        page.get_by_role("button", name="Keep the lists as they are").click()

        expect(
            page.get_by_role("heading", name="The Curator’s suggestion")
        ).to_have_count(0)
        expect(page.get_by_role("button", name=ASK)).to_be_visible()
        assert entries(page, "Styles") == before
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= PHONE["width"]

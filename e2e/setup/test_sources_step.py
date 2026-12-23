"""Browser coverage for the step of the first-time setup that asks where details come
from."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.first_setup import (
    first_visit,
    go_to,
    heading,
    ledge,
    press,
    step_count,
    summary_row,
)
from pages.wikiart import codes, enter_keys, keys_box, wikiart_switch
from support.fake_wikiart import WikiArt
from support.folder_walls import DESKTOP, PHONE

ASKED = "Where do details come from?"


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_adding_wikiart_with_its_keys(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    wikiart: WikiArt,
    screen: dict[str, int],
) -> None:
    data = tmp_path / "data"
    with first_visit(browser, art_root, data, screen, wikiart.base) as page:
        go_to(page, "sources")
        expect(heading(page)).to_have_text(ASKED)
        expect(step_count(page)).to_have_text("Step 4 of 6")
        expect(
            page.get_by_text("When you edit a work, Artwall can look")
        ).to_be_visible()
        expect(page.get_by_text("Curator")).to_have_count(0)
        museums = (
            "Art Institute of Chicago",
            "The Met",
            "Cleveland Museum of Art",
            "Rijksmuseum",
        )
        for name in ("Wikidata", *museums, "Wikipedia"):
            expect(page.get_by_role("switch", name=f"Use {name}")).to_be_checked()
        expect(
            page.get_by_text("Mainly for more accurate descriptions")
        ).to_be_visible()
        expect(wikiart_switch(page)).to_have_count(0)

        page.get_by_role("button", name="Add WikiArt").click()
        link = page.get_by_role("link", name="Get your keys")
        expect(link).to_have_attribute(
            "href", "https://www.wikiart.org/en/App/GetApi/GetKeys"
        )
        expect(link).to_have_attribute("target", "_blank")
        expect(keys_box(page)).to_contain_text("No keys yet")
        assert page.evaluate("document.documentElement.scrollWidth") <= screen["width"]
        enter_keys(page)

        expect(keys_box(page)).to_contain_text("Your keys work")
        expect(wikiart_switch(page)).to_be_checked()
        # Without a model, there is no Curator to tell about.
        expect(page.get_by_text("Curator")).to_have_count(0)
        for field in codes(page):
            expect(field).to_have_value("")
            expect(field).to_have_attribute("placeholder", "A key is stored")

        press(page, "Next")
        expect(heading(page)).to_have_text("How do you want to sort it?")
        press(page, "Next")
        expect(summary_row(page, "Sources")).to_contain_text("WikiArt")
        page.get_by_role("button", name="Change Sources").click()
        expect(heading(page)).to_have_text(ASKED)
        expect(wikiart_switch(page)).to_be_checked()


def test_keys_that_do_not_work_can_be_corrected(
    browser: Browser, art_root: Path, tmp_path: Path, wikiart: WikiArt
) -> None:
    """They stay in the fields, and the next ones are checked without a button."""
    data = tmp_path / "data"
    with first_visit(browser, art_root, data, wikiart=wikiart.base) as page:
        go_to(page, "sources")
        page.get_by_role("button", name="Add WikiArt").click()
        enter_keys(page, access="wrong")

        expect(keys_box(page)).to_contain_text("WikiArt does not accept these keys")
        access, _ = codes(page)
        expect(access).to_have_value("wrong")
        expect(access).to_have_attribute("aria-invalid", "true")
        expect(wikiart_switch(page)).to_have_count(0)

        access.fill("access-c0de/1")
        expect(keys_box(page)).to_contain_text("Your keys work")


def test_a_wikiart_that_does_not_answer_can_be_tried_again(
    browser: Browser, art_root: Path, tmp_path: Path, wikiart: WikiArt
) -> None:
    data = tmp_path / "data"
    with first_visit(browser, art_root, data, wikiart=wikiart.base) as page:
        go_to(page, "sources")
        page.get_by_role("button", name="Add WikiArt").click()
        wikiart.busy = True
        enter_keys(page)
        expect(keys_box(page)).to_contain_text("WikiArt is busy. Try again in 5")
        wikiart.busy = False
        # The server waits as long as WikiArt asked, and says so meanwhile.
        page.get_by_role("button", name="Try again").click()
        expect(keys_box(page)).to_contain_text("WikiArt is busy")
        expect(keys_box(page)).to_be_focused()


def test_the_step_can_be_left_as_it_is(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Without keys, and with a source switched off, which a reload keeps."""
    with first_visit(browser, art_root, tmp_path / "data") as page:
        go_to(page, "sources")
        met = page.get_by_role("switch", name="Use The Met")
        met.focus()
        page.keyboard.press("Space")
        expect(met).not_to_be_checked()

        page.reload(wait_until="domcontentloaded")
        expect(heading(page)).to_have_text(ASKED)
        expect(met).not_to_be_checked()
        ledge(page).get_by_role("button", name="Next").focus()
        page.keyboard.press("Enter")
        expect(heading(page)).to_have_text("How do you want to sort it?")
        press(page, "Back")
        expect(heading(page)).to_have_text(ASKED)
        press(page, "Back")
        expect(heading(page)).to_have_text("Who does the work?")

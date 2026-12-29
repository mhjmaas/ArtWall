"""Browser coverage for starting over in Settings."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from artwall.catalog.emptying import COPY_NAME
from artwall.lookup.asking.contact import ContactStore
from pages.first_setup import heading, pass_the_language, step_count
from pages.home_assistant import expect_heading, inside, opened_panel
from pages.language import speak, words_in
from pages.setup import holds, mark, opened_setup, part_card
from pages.starting_over import (
    SETTINGS_TOO,
    ask_to_start_over,
    listed,
    open_start_over,
)
from support.folder_walls import PHONE, TABLET
from support.told import refusal

FIRST_STEP = "Which folders hold art?"
SETTINGS = "Your settings and keys"


def expect_first_setup(page: Page, count: str = "Step 1 of 6") -> None:
    """Wait until the first-time setup shows the folders, with the scanned art. They are
    its first step while the language stays with the settings."""
    expect(heading(page)).to_have_text(FIRST_STEP)
    expect(step_count(page)).to_have_text(count)
    expect(holds(page, "Albums")).to_be_visible()


def test_it_asks_first_and_then_opens_the_first_time_setup(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data_dir = tmp_path / "data"
    with opened_setup(browser, art_root, data_dir) as page:
        ContactStore(data_dir).set("me@example.org")
        with page.expect_response("**/api/folders/mark"):
            mark(page, "Albums", "Art")
        page.evaluate("localStorage.setItem('artwall-draft:old', '{}')")
        page.evaluate("localStorage.setItem('artwall-place', '{}')")
        open_start_over(page)

        question = ask_to_start_over(page)
        expect(question).to_contain_text("Start over with an empty catalog?")
        expect(question).to_contain_text("Your settings and keys stay.")
        expect(question.get_by_role("button", name="Keep everything")).to_be_focused()
        page.keyboard.press("Escape")
        expect(question).to_be_hidden()
        expect(page).to_have_url(re.compile("/setup/start-over$"))

        ask_to_start_over(page).get_by_role("button", name="Start over").click()

        expect_first_setup(page)
        art = holds(page, "Albums").get_by_role("button").filter(has_text="Art")
        expect(art.first).to_have_attribute("aria-pressed", "false")
        assert ContactStore(data_dir).get() == "me@example.org"
        # Unsaved edits of the old catalog are not offered in the new one.
        assert page.evaluate("localStorage.getItem('artwall-draft:old')") is None
        # Neither is the place on its wall.
        assert page.evaluate("localStorage.getItem('artwall-place')") is None


def test_the_settings_and_keys_go_when_the_user_checks_that(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data_dir = tmp_path / "data"
    with opened_setup(browser, art_root, data_dir) as page:
        ContactStore(data_dir).set("me@example.org")
        open_start_over(page)
        choice = page.get_by_role("checkbox", name=SETTINGS_TOO)
        expect(choice).not_to_be_checked()
        expect(listed(page, "What stays")).to_contain_text(SETTINGS)
        expect(listed(page, "What goes")).not_to_contain_text(SETTINGS)
        choice.check()
        expect(listed(page, "What goes")).to_contain_text(SETTINGS)
        expect(listed(page, "What stays")).not_to_contain_text(SETTINGS)

        question = ask_to_start_over(page)
        expect(question).to_contain_text("Remove the catalog, settings and keys?")
        question.get_by_role("button", name="Start over").click()

        expect(step_count(page)).to_have_text("Step 1 of 7")
        pass_the_language(page)
        expect_first_setup(page, "Step 2 of 7")
        assert ContactStore(data_dir).get() is None


def test_when_it_fails_it_says_why_and_can_be_tried_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_start_over(page)
        page.route(
            "**/api/start-over",
            lambda route: route.fulfill(status=500, json=refusal("catalog-not-copied")),
        )
        ask_to_start_over(page).get_by_role("button", name="Start over").click()
        expect(page.get_by_role("alert")).to_contain_text("so it did not start over.")

        page.unroute("**/api/start-over")
        ask_to_start_over(page).get_by_role("button", name="Start over").click()

        expect_first_setup(page)


def test_in_home_assistant_it_opens_the_first_time_setup_too(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """And not Settings again, which is the address that Home Assistant had."""
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        frame = inside(page)
        frame.get_by_role("button", name="Menu").click()
        frame.get_by_role("link", name="Settings").click()
        page.wait_for_url("**/setup/folders")
        frame.get_by_role("button", name="Start over").click()

        ask_to_start_over(frame).get_by_role("button", name="Start over").click()

        expect_heading(page, FIRST_STEP)
        page.wait_for_url("**/first-setup")


@pytest.mark.parametrize("screen", [PHONE, TABLET], ids=["phone", "tablet"])
def test_on_phones_and_tablets_it_fits(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        open_start_over(page)

        width = page.evaluate("document.documentElement.scrollWidth")

        assert width <= screen["width"]
        expect(ask_to_start_over(page)).to_be_in_viewport(ratio=1)


def test_in_dutch_no_english_is_left(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_start_over(page)
        english = everything_said(page, "Start over")
        speak(page, "nl")
        page.reload()

        dutch = everything_said(page, "Opnieuw beginnen")

        assert english & dutch == set()
        assert {
            "Met een lege catalogus",
            "Wat verdwijnt",
            "Alles houden",
            "Opnieuw beginnen met een lege catalogus?",
            (
                "Je catalogus is nu leeg, maar Artwall kon de rest niet verwijderen."
                " Probeer het opnieuw."
            ),
        } <= dutch


def everything_said(page: Page, start: str) -> set[str]:
    """Return all words of Start over, with both questions and an error."""
    card = part_card(page)
    begin = card.get_by_role("button", name=start)
    begin.wait_for()
    said = words_in(card) | words_in(page.locator(".setup-pick[aria-current=page]"))
    page.route(
        "**/api/start-over",
        lambda route: route.fulfill(
            status=500,
            json={"detail": {"code": "not-everything-removed", "values": {}}},
        ),
    )
    for settings_too in (True, False):
        card.get_by_role("checkbox").set_checked(settings_too)
        begin.click()
        question = page.get_by_role("alertdialog")
        said |= words_in(question)
        question.get_by_role("button", name=start).click()
        expect(page.get_by_role("alert")).to_be_visible()
        said |= words_in(card)
    return said


def test_the_servers_reason_shows_in_words(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data_dir = tmp_path / "data"
    with opened_setup(browser, art_root, data_dir) as page:
        # As a disk that is full, it does not take the copy.
        (data_dir / COPY_NAME).mkdir()
        with page.expect_response("**/api/folders/mark"):
            mark(page, "Albums", "Art")
        open_start_over(page)

        ask_to_start_over(page).get_by_role("button", name="Start over").click()

        expect(page.get_by_role("alert")).to_have_text(
            "Artwall could not save a copy of your catalog, so it did not start over."
            " Your catalog, settings and keys are as they were. The disk may be full."
        )

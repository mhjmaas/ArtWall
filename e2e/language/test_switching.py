"""Browser coverage for choosing the language in Settings, which changes the page at
once."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.home_assistant import inside, opened_panel
from pages.language import (
    choice_of,
    is_same_page,
    language_choice,
    mark_page,
    words_in,
)
from pages.setup import note_of_part, open_part, opened_setup, title
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server
from support.told import refusal
from support.waiting import released, wait_until


def page_words(page: Page) -> set[str]:
    return words_in(page.locator("#root"))


def test_the_page_can_speak_what_the_server_offers(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Each in the same order, by the same name."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_part(page, "Language")
        offered = page.request.get("/api/language").json()["offered"]
        shown = language_choice(page).locator("label")
        expect(shown).to_have_text([one["name"] for one in offered])


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_the_whole_page_changes_at_once(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Before anything is stored, and without a load. Whoever cannot read it finds the
    way back."""
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        open_part(page, "Language")
        held: list[Route] = []
        page.route("**/api/language", held.append)
        mark_page(page)
        expect(choice_of(page, "English")).to_be_checked()
        english = page_words(page)

        choice_of(page, "Nederlands").check()

        expect(page.locator("html")).to_have_attribute("lang", "nl")
        expect(title(page)).to_have_text("Taal")
        expect(language_choice(page)).to_have_accessible_name("Taal")
        expect(page).to_have_title("Artwall — Lokale galerij")
        wait_until(page, lambda: len(held) == 1, "the choice to be sent")
        # What is called the same in both.
        assert english & page_words(page) <= {
            "Artwall",
            "English",
            "Language",
            "Nederlands",
        }

        released(page, held[0])
        assert is_same_page(page)
        page.goto("/setup")
        expect(note_of_part(page, "language")).to_have_text("Language: Nederlands")
        expect(note_of_part(page, "language").locator("[lang=en]")).to_have_text(
            "Language"
        )
        page.unroute("**/api/language")
        open_part_in_dutch(page)
        choice_of(page, "English").check()
        expect(title(page)).to_have_text("Language")
        assert page_words(page) >= {
            "For everything in Artwall, and for what the Curator writes."
        }


def open_part_in_dutch(page: Page) -> None:
    page.locator('[data-part="language"]').click()
    expect(title(page)).to_have_text("Taal")


def test_a_keyboard_alone_can_choose(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The focus stays on the choice, and a screen reader hears each name in its own
    language, and which one is chosen."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        part = page.locator('[data-part="language"]')
        part.focus()
        page.keyboard.press("Enter")
        chosen = choice_of(page, "English")
        for _ in range(10):
            if chosen.evaluate("one => one === document.activeElement"):
                break
            page.keyboard.press("Tab")
        expect(chosen).to_be_focused()

        page.keyboard.press("ArrowDown")

        dutch = choice_of(page, "Nederlands")
        expect(dutch).to_be_focused()
        expect(dutch).to_be_checked()
        expect(chosen).not_to_be_checked()
        assert language_choice(page).locator("label").evaluate_all(
            "(all) => all.map((one) => [one.lang, one.textContent])"
        ) == [["en", "English"], ["nl", "Nederlands"]]
        expect(page.locator("html")).to_have_attribute("lang", "nl")


def test_a_choice_that_is_not_kept_goes_back(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_part(page, "Language")
        page.route(
            "**/api/language",
            lambda route: route.fulfill(status=500, json=refusal("request-left")),
        )
        choice_of(page, "Nederlands").check()
        expect(page.get_by_role("alert")).to_have_text(
            "The language could not be changed. The request was closed."
        )
        expect(choice_of(page, "English")).to_be_checked()
        expect(page.locator("html")).to_have_attribute("lang", "en")

        page.unroute("**/api/language")
        choice_of(page, "Nederlands").check()
        expect(page.get_by_role("alert")).to_have_count(0)
        expect(title(page)).to_have_text("Taal")


def test_the_last_of_two_quick_choices_stays(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_part(page, "Language")
        held: list[Route] = []
        page.route("**/api/language", held.append)
        choice_of(page, "Nederlands").check()
        choice_of(page, "English").check()
        wait_until(page, lambda: len(held) == 1, "the first choice")
        released(page, held[0])
        wait_until(page, lambda: len(held) == 2, "the second choice")
        expect(title(page)).to_have_text("Language")
        released(page, held[1])
        expect(title(page)).to_have_text("Language")
        assert page.request.get("/api/language").json()["chosen"] == "en"


def test_it_stays_after_a_restart_and_on_another_device(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The page is in the language before any script runs."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url)
        page.goto("/setup/language", wait_until="domcontentloaded")
        # It shows before it is kept, and loading the page anew would cancel that.
        with page.expect_response("**/api/language"):
            choice_of(page, "Nederlands").check()
        page.reload(wait_until="domcontentloaded")
        expect(title(page)).to_have_text("Taal")
        expect(choice_of(page, "Nederlands")).to_be_checked()
    with running_server(art_root, tmp_path / "data") as base_url:
        device = browser.new_context(java_script_enabled=False).new_page()
        device.goto(base_url)
        expect(device).to_have_title("Artwall — Lokale galerij")
        expect(device.locator("html")).to_have_attribute("lang", "nl")
        assert "Artwall heeft JavaScript nodig" in device.content()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_in_home_assistant_it_can_be_chosen_too(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_panel(browser, art_root, tmp_path / "data", screen) as (page, _):
        frame = inside(page)
        wait_for_artwork(frame)  # type: ignore[arg-type]
        open_menu(frame).get_by_role("link", name="Settings").click()  # type: ignore[arg-type]
        open_part(frame, "Language")
        choice_of(frame, "Nederlands").check()
        expect(title(frame)).to_have_text("Taal")
        page.reload(wait_until="domcontentloaded")
        expect(title(inside(page))).to_have_text("Taal")

"""Browser coverage for what a draft waits for before it is offered, and the language in
which it goes on."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.edit_form import (
    box,
    button,
    count,
    origin_of_title,
    saved_elsewhere,
    text,
    wait_until_draft_is_kept,
)
from pages.edit_languages import IN_DUTCH, IN_ENGLISH, edit, opened_work, title
from pages.language import speak
from support.waiting import released, wait_until


def leave(page: Page) -> None:
    """Load the page anew, once the edits are kept."""
    wait_until_draft_is_kept(page)
    page.once("dialog", lambda dialog: dialog.accept())
    page.reload(wait_until="domcontentloaded")


def test_edits_are_offered_with_the_form_before_the_names_have_loaded(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_work(browser, art_root, tmp_path) as (page, _):
        edit(page, "Edit")
        text(page, "Year").fill("1901")
        box(page, "Tags").fill("sea")
        page.keyboard.press("Enter")
        leave(page)
        held: list[Route] = []
        page.route("**/api/art/options*", held.append)

        button(page, "Edit").click()
        expect(page.get_by_role("alertdialog")).to_contain_text("2 changes")
        button(page, "Go on").click()
        expect(text(page, "Year")).to_have_value("1901")
        wait_until(page, lambda: bool(held), "the form asked for the names")
        released(page, held.pop())
        expect(count(page)).to_contain_text("2")


def test_a_draft_from_before_a_switch_is_saved_in_its_own_language(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    dutch = {"title": IN_DUTCH, "language": "nl"}
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH, dutch) as (page, address):
        speak(page, "nl")
        edit(page)
        text(page, "Titel").fill("De avondzon")
        text(page, "Jaar").fill("1901")
        leave(page)
        button(page, "Bewerken").click()
        question = page.get_by_role("alertdialog")
        expect(question).to_contain_text(
            "Je hebt hier eerder 2 wijzigingen gemaakt, en die niet opgeslagen."
        )

        speak(page, "en")
        page.reload(wait_until="domcontentloaded")
        button(page, "Edit").click()
        expect(question).to_contain_text(
            "You made 2 changes here before, in Dutch, and did not save them."
        )
        button(page, "Go on").click()
        expect(text(page, "Title")).to_have_value("De avondzon")
        # Nobody changed the title since, so there is none to choose instead.
        expect(saved_elsewhere(page)).to_have_count(0)
        # It is still a draft in Dutch when the page goes away once more.
        leave(page)
        button(page, "Edit").click()
        expect(question).to_contain_text("in Dutch")
        button(page, "Go on").click()
        expect(origin_of_title(page)).to_have_text("From: You, in Dutch")
        button(page, "Save details").click()

        assert title(page) == "The Sunset"
        assert page.request.get(address).json()["year"] == 1901
        speak(page, "nl")
        expect(page.get_by_role("heading", level=1)).to_have_text("De avondzon")


@pytest.mark.parametrize("answers", [True, False])
def test_a_draft_waits_for_the_work_in_its_language(
    browser: Browser, art_root: Path, tmp_path: Path, answers: bool
) -> None:
    """What was typed is not lost while Artwall is asked, nor when it does not answer."""
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH) as (page, _):
        speak(page, "nl")
        edit(page)
        text(page, "Titel").fill(IN_DUTCH)
        leave(page)
        speak(page, "en")
        page.reload(wait_until="domcontentloaded")
        held: list[Route] = []
        page.route("**/api/art/*language=nl", held.append)
        button(page, "Edit").click()
        text(page, "Year").fill("1901")
        expect(page.get_by_role("alertdialog")).to_have_count(0)
        if answers:
            held[0].continue_()
        else:
            held[0].abort()

        button(page, "Go on").click()
        expect(text(page, "Title")).to_have_value(IN_DUTCH)
        button(page, "Save details").click()
        assert title(page) == "The Sunset"
        speak(page, "nl")
        expect(page.get_by_role("heading", level=1)).to_have_text(IN_DUTCH)


def test_a_draft_of_an_older_artwall_is_in_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It had no other language, so it did not tell."""
    with opened_work(browser, art_root, tmp_path) as (page, address):
        edit(page, "Edit")
        text(page, "Title").fill("The Sunset")
        leave(page)
        page.evaluate(
            """() => {
                const [key] = Object.keys(localStorage).filter((one) => /draft/.test(one));
                const { language, ...older } = JSON.parse(localStorage.getItem(key));
                if (language !== "en") throw new Error(language);
                localStorage.setItem(key, JSON.stringify(older));
            }"""
        )
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        button(page, "Bewerken").click()
        expect(page.get_by_role("alertdialog")).to_contain_text(
            "Je hebt hier eerder 1 wijziging gemaakt, in het Engels, en die niet"
            " opgeslagen."
        )
        button(page, "Verdergaan").click()
        button(page, "Opslaan").click()
        assert title(page) == "The Sunset"
        texts = page.request.get(address).json()["texts"]
        assert texts["title"]["language"] == "en"

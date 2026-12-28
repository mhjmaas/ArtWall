"""Browser coverage for the title and the description in the form, which can be in another
language than the one that Artwall is in."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.detail import opened_artwork
from pages.edit_form import (
    box,
    button,
    origin_of_description,
    origin_of_title,
    origins,
    text,
)
from pages.language import speak
from support.files import describe_sunset

IN_ENGLISH = {"title": "The Sunset", "description": "A red sky.", "language": "en"}
IN_DUTCH = "De zonsondergang"


@contextmanager
def opened_work(
    browser: Browser, art_root: Path, tmp_path: Path, *edits: dict[str, Any]
) -> Iterator[tuple[Page, str]]:
    """Open Sunset One after these edits, with its address in the API."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        works = page.request.get("/api/art").json()["items"]
        [id] = [one["id"] for one in works if one["title"] == "Sunset One"]
        address = f"/api/art/{id}"
        for edit in edits:
            assert page.request.patch(address, data=edit).ok
        yield page, address


def title(page: Page) -> str:
    """Return the title that the label shows, once the form is closed."""
    expect(page.locator(".edit-form")).to_have_count(0)
    return page.get_by_role("heading", level=1).inner_text()


def edit(page: Page, name: str = "Bewerken") -> None:
    page.reload(wait_until="domcontentloaded")
    button(page, name).click()


def test_a_text_in_another_language_tells_so_and_stays_as_it_is(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH) as (page, address):
        speak(page, "nl")
        edit(page)
        expect(origin_of_title(page)).to_have_text("Van: Jij, in het Engels")
        expect(origin_of_description(page)).to_have_text("Van: Jij, in het Engels")
        expect(text(page, "Titel")).to_have_attribute("lang", "en")

        text(page, "Titel").fill("Iets anders")
        expect(origin_of_title(page)).to_have_text("Van: Jij")
        assert text(page, "Titel").get_attribute("lang") is None
        text(page, "Titel").fill("The Sunset")
        text(page, "Jaar").fill("1901")
        expect(page.locator(".edit-count")).to_contain_text("1 wijziging")
        button(page, "Opslaan").click()

        assert title(page) == "The Sunset"
        saved = page.request.get(address).json()
        assert saved["year"] == 1901
        # Only what the file told stands beside it, and nothing in Dutch.
        assert saved["texts"]["title"]["language"] == "en"
        assert saved["texts"]["title"]["others"] == ["und"]


def test_a_title_that_is_typed_stands_beside_the_english_one(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH) as (page, _):
        speak(page, "nl")
        edit(page)
        text(page, "Titel").fill(IN_DUTCH)
        button(page, "Opslaan").click()
        assert title(page) == IN_DUTCH

        speak(page, "en")

        expect(page.get_by_role("heading", level=1)).to_have_text("The Sunset")


def test_an_emptied_title_shows_the_one_that_comes_in_grey(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    dutch = {"title": IN_DUTCH, "language": "nl"}
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH, dutch) as (page, _):
        speak(page, "nl")
        edit(page)
        field = text(page, "Titel")
        field.fill("")
        expect(field).to_have_attribute("placeholder", "The Sunset")
        expect(field).to_have_attribute("lang", "en")
        button(page, "Opslaan").click()

        assert title(page) == "The Sunset"
        # From then on, it is in the form as what shows.
        edit(page)
        expect(field).to_have_value("The Sunset")
        expect(origin_of_title(page)).to_have_text("Van: Jij, in het Engels")


def test_an_emptied_description_tells_what_stays(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH) as (page, _):
        speak(page, "nl")
        edit(page)
        note = page.get_by_text("Alleen leeg in het Nederlands.")
        expect(note).to_have_count(0)
        text(page, "Beschrijving").fill(" ")
        expect(note).to_have_text(
            "Alleen leeg in het Nederlands. In het Engels blijft de tekst staan."
        )
        expect(text(page, "Beschrijving")).to_have_accessible_description(
            "Van: Jij Alleen leeg in het Nederlands. In het Engels blijft de tekst staan."
        )
        button(page, "Opslaan").click()
        label = page.get_by_role("region", name="Bordje bij het werk")
        expect(label).to_be_visible()
        expect(label).not_to_contain_text("A red sky.")

        speak(page, "en")
        label = page.get_by_role("region", name="Artwork label")
        expect(label).to_contain_text("A red sky.")


def test_the_form_keeps_the_language_that_it_was_opened_in(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Somebody else switches while it is open."""
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH) as (page, address):
        speak(page, "nl")
        edit(page)
        text(page, "Titel").fill(IN_DUTCH)

        speak(page, "en")

        expect(origin_of_title(page)).to_have_text("From: You, in Dutch")
        expect(text(page, "Title")).to_have_attribute("lang", "nl")
        expect(origin_of_description(page)).to_have_text("From: You, in English")
        text(page, "Description").fill("")
        note = "Empty in Dutch only. The text in English stays."
        expect(page.get_by_text(note)).to_be_visible()
        button(page, "Save details").click()
        assert title(page) == "The Sunset"
        assert page.request.get(address).json()["description"] == "A red sky."
        speak(page, "nl")
        expect(page.get_by_role("heading", level=1)).to_have_text(IN_DUTCH)
        assert page.request.get(address).json()["description"] is None


def leave(page: Page) -> None:
    """Load the page anew, once the edits are kept."""
    page.wait_for_function("Object.keys(localStorage).some(key => /draft/.test(key))")
    page.once("dialog", lambda dialog: dialog.accept())
    page.reload(wait_until="domcontentloaded")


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
        expect(page.locator(".found-value")).to_have_count(0)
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


def test_who_never_switched_sees_the_form_as_it_was(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also with a title of which nobody knows the language, below a correction."""
    describe_sunset(art_root, title="Sunset at sea", description="Boats.")
    with opened_artwork(
        browser,
        art_root,
        tmp_path / "data",
        reduced_motion="reduce",
        link_title="Sunset at sea",
    ) as page:
        button(page, "Edit").click()
        expect(origin_of_title(page)).to_have_text("From: Your file")
        text(page, "Title").fill("Sunset at the sea")
        text(page, "Description").fill("")
        expect(origin_of_title(page)).to_have_text("From: You")
        expect(page.get_by_text("Empty in")).to_have_count(0)
        button(page, "Save details").click()
        assert title(page) == "Sunset at the sea"

        button(page, "Edit").click()
        assert page.locator(".edit-form [lang]").count() == 0
        text(page, "Title").fill("")
        assert text(page, "Title").get_attribute("placeholder") is None
        button(page, "Save details").click()
        expect(page.locator(".edit-problem")).to_have_text("Enter a title.")


@pytest.mark.parametrize(
    ("kept", "words"),
    [(False, "Vertaald door de Curator"), (True, "Zo gelaten door de Curator")],
)
def test_the_origin_of_a_translation_tells_who_made_it(
    browser: Browser, art_root: Path, tmp_path: Path, kept: bool, words: str
) -> None:
    link = "https://www.wikidata.org/wiki/Q1"
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH) as (page, _):
        speak(page, "nl")

        def translated(route: Route) -> None:
            work = route.fetch().json()
            work["title"] = IN_DUTCH
            work["origins"]["title"] = {"type": "curator", "link": link}
            work["texts"]["title"] |= {
                "language": "nl",
                "made_from": "en",
                "kept": kept,
            }
            route.fulfill(body=json.dumps(work), content_type="application/json")

        page.route("**/api/art/~*", translated)
        edit(page)
        expect(origin_of_title(page)).to_have_text(f"Van: {words}")
        expect(page.get_by_role("link", name=words)).to_have_attribute("href", link)


def test_a_tag_and_a_style_say_nothing_about_a_language(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    about = {"style": "Baroque", "tags": ["picnics"], "artist": "Anna Vos"}
    with opened_work(browser, art_root, tmp_path, about) as (page, _):
        speak(page, "nl")
        edit(page)
        expect(box(page, "Stijl")).to_have_value("Barok")
        expect(origins(page).filter(has_text="Engels")).to_have_count(0)

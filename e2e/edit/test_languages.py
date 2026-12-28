"""Browser coverage for the title and the description in the form, which can be in another
language than the one that Artwall is in."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.detail import opened_artwork
from pages.edit_form import (
    box,
    button,
    count,
    origin_of_description,
    origin_of_title,
    origins,
    text,
    told_languages,
)
from pages.edit_languages import IN_DUTCH, IN_ENGLISH, edit, opened_work, title
from pages.language import speak
from pages.sources import problems
from support.files import describe_sunset
from support.waiting import wait_until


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
        expect(count(page)).to_contain_text("1 wijziging")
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


def test_the_title_follows_a_switch_while_the_wall_still_loads(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The page then opens with a wall from after the switch, and nothing else tells it
    that its artwork is from before."""
    dutch = {"title": IN_DUTCH, "language": "nl"}
    with opened_work(browser, art_root, tmp_path, IN_ENGLISH, dutch) as (page, _):
        speak(page, "nl")
        held: list[Route] = []
        page.route("**/api/art?*", held.append)
        page.reload(wait_until="domcontentloaded")
        heading = page.get_by_role("heading", level=1)
        expect(heading).to_have_text(IN_DUTCH)
        wait_until(page, lambda: bool(held), "the page to ask for the wall")

        speak(page, "en")

        expect(heading).to_have_text("The Sunset")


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
        assert told_languages(page).count() == 0
        text(page, "Title").fill("")
        assert text(page, "Title").get_attribute("placeholder") is None
        button(page, "Save details").click()
        expect(problems(page)).to_have_text("Enter a title.")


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

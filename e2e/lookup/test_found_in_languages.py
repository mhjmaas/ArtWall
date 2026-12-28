"""Looking a work up, and using what was found, when its texts are in several
languages."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.detail import opened_artwork
from pages.edit_form import box, button, origin_of_title, text
from pages.edit_languages import edit, title
from pages.language import speak
from pages.lookup_panel import (
    fill_box,
    filled_from,
    found_value,
    result,
    searched_line,
    searches,
    use_sources,
    words,
)
from support.fake_source import BEDROOM, Museum
from support.fake_wikidata import Wikidata, item_id, name, open_wikidata, work

CLEVELAND = "Cleveland Museum of Art"
LOOK_UP = "Opzoeken"
SAVE = "Opslaan"
ITEMS = {
    "Q1": work({"en": "Water Lilies", "nl": "Waterlelies"}, P170=[item_id("Q5")]),
    "Q2": work({"en": "Water Lilies at dusk"}, P170=[item_id("Q5")]),
    "Q5": name("Claude Monet"),
}
ENGLISH_BEDROOM = {**BEDROOM, "term_titles": ["harbour"], "style_title": "Baroque"}


@contextmanager
def dutch_form(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    *edits: dict[str, Any],
    wikidata: Wikidata | None = None,
    sources: dict[str, str] | None = None,
    language: str = "nl",
) -> Iterator[Page]:
    """Open the form of Sunset One in a language, after these edits."""
    at = {} if wikidata is None else {"wikidata": wikidata.base}
    options = {"reduced_motion": "reduce", **at}
    with opened_artwork(browser, art_root, tmp_path / "data", **options) as page:
        use_sources(
            page,
            museum,
            with_wikidata=wikidata is not None,
            **({CLEVELAND: "/search"} if sources is None else sources),
        )
        works = page.request.get("/api/art").json()["items"]
        [id] = [one["id"] for one in works if one["title"] == "Sunset One"]
        for changes in edits:
            assert page.request.patch(f"/api/art/{id}", data=changes).ok
        speak(page, language)
        edit(page, "Bewerken" if language == "nl" else "Edit")
        yield page


def in_both(page: Page) -> dict[str, tuple[str, str]]:
    """Return the title on the label in each language, with who gave it."""
    found = {}
    for language in ("nl", "en"):
        speak(page, language)
        edit(page, "Bewerken" if language == "nl" else "Edit")
        origin = origin_of_title(page).text_content() or ""
        button(page, "Annuleren" if language == "nl" else "Cancel").click()
        found[language] = (title(page), origin.partition(": ")[2])
    return found


@pytest.fixture
def lilies() -> Iterator[Wikidata]:
    """A work that Wikidata has in English and Dutch, and one only in English."""
    with open_wikidata() as wikidata:
        wikidata.items = ITEMS
        yield wikidata


def look_up(page: Page, words_to_type: str) -> None:
    button(page, LOOK_UP).click()
    words(page, "Woorden om naar te zoeken").fill(words_to_type)
    words(page, "Woorden om naar te zoeken").press("Enter")


def test_a_museum_is_searched_with_the_english_title(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Until the user changes the words, which are used as they are everywhere."""
    museum.answers["/search"] = {"data": [ENGLISH_BEDROOM]}
    english = {"title": "Water Lilies", "artist": "Claude Monet", "language": "en"}
    dutch = {"title": "Waterlelies", "language": "nl"}
    sources = {CLEVELAND: "/search", "The Met": "/search", "Museum": "/own"}
    museum.answers["/own"] = {"data": []}
    with dutch_form(
        browser, art_root, tmp_path, museum, english, dutch, sources=sources
    ) as page:
        button(page, LOOK_UP).click()
        field = words(page, "Woorden om naar te zoeken")
        expect(field).to_have_value("Waterlelies Claude Monet")
        expect(result(page, "The Bedroom", "Opzoeken")).to_have_count(2)
        # Nobody knows the languages of the user's own source.
        assert sorted(searches(museum)) == [
            "Water Lilies Claude Monet",
            "Water Lilies Claude Monet",
            "Waterlelies Claude Monet",
        ]
        line = searched_line(page)
        expect(line).to_have_text(
            "Gezocht in The Met en in het Cleveland Museum of Art naar"
            " “Water Lilies Claude Monet”."
        )
        # A screen reader reads the title as English.
        title_in_english = line.get_by_text("Water Lilies Claude Monet", exact=True)
        expect(title_in_english).to_have_attribute("lang", "en")

        field.fill("Waterlelies")
        expect(line).to_have_count(0)
        museum.requests.clear()
        field.press("Enter")
        expect(result(page, "The Bedroom", "Opzoeken")).to_have_count(2)
        assert set(searches(museum)) == {"Waterlelies"}
        expect(line).to_have_count(0)


def test_nothing_tells_a_language_when_everything_is_in_english(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [BEDROOM]}
    with dutch_form(
        browser, art_root, tmp_path, museum, {"title": "Evening"}, language="en"
    ) as page:
        button(page, "Look it up").click()
        result(page, "The Bedroom").click()
        assert searches(museum) == ["Evening"]
        expect(searched_line(page)).to_have_count(0)
        expect(found_value(page, "Use this title")).to_have_text("The Bedroom")
        button(page, "Use everything found").click()
        expect(page.get_by_text("In English")).to_have_count(0)
        expect(page.get_by_text("in English")).to_have_count(0)


def test_a_result_shows_the_titles_of_the_page_and_brings_all_of_them(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, lilies: Wikidata
) -> None:
    with dutch_form(
        browser, art_root, tmp_path, museum, wikidata=lilies, sources={}
    ) as page:
        look_up(page, "Water Lilies")
        expect(result(page, "Water Lilies at dusk", "Opzoeken")).to_have_count(1)
        result(page, "Waterlelies", "Opzoeken").click()
        row = found_value(page, "Deze titel gebruiken")
        expect(row).to_have_text("Waterlelies")
        button(page, "Deze titel gebruiken").click()
        button(page, SAVE).click()
        assert title(page) == "Waterlelies"
        assert in_both(page) == {
            "nl": ("Waterlelies", "Wikidata"),
            "en": ("Water Lilies", "Wikidata"),
        }


def test_a_title_that_is_only_in_english_says_so_and_is_saved_as_that(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [ENGLISH_BEDROOM]}
    dutch = {"title": "Een kamer", "artist": "Ada", "language": "nl"}
    with dutch_form(browser, art_root, tmp_path, museum, dutch) as page:
        button(page, LOOK_UP).click()
        result(page, "The Bedroom", "Opzoeken").click()
        row = found_value(page, "Deze titel gebruiken")
        expect(row).to_have_text("The BedroomIn het Engels")

        # The Dutch title stays, and the empty description is filled.
        button(page, "Alles overnemen").click()
        expect(box(page, "Kunstenaar")).to_have_value("Vincent van Gogh")
        expect(text(page, "Titel")).to_have_value("Een kamer")
        expect(text(page, "Beschrijving")).to_have_value(
            "His room in Arles & its bed.\n\nOne of 3."
        )
        expect(row).to_be_visible()

        button(page, "Deze titel gebruiken").click()
        expect(text(page, "Titel")).to_have_value("The Bedroom")
        expect(filled_from(page, "Titel ongedaan maken")).to_have_text(
            f"Van het {CLEVELAND}, in het Engels"
        )
        button(page, SAVE).click()
        assert in_both(page) == {
            "nl": ("The Bedroom", f"{CLEVELAND}, in het Engels"),
            "en": ("The Bedroom", CLEVELAND),
        }


def test_undo_puts_back_every_language(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, lilies: Wikidata
) -> None:
    english = {"title": "Sunset", "language": "en"}
    dutch = {"title": "Zonsondergang", "language": "nl"}
    with dutch_form(
        browser,
        art_root,
        tmp_path,
        museum,
        english,
        dutch,
        wikidata=lilies,
        sources={},
    ) as page:
        look_up(page, "dusk")
        result(page, "Water Lilies at dusk", "Opzoeken").click()
        button(page, "Deze titel gebruiken").click()
        button(page, "Titel ongedaan maken").click()
        text(page, "Jaar").fill("1908")
        button(page, SAVE).click()
        assert in_both(page) == {
            "nl": ("Zonsondergang", "Jij"),
            "en": ("Sunset", "You"),
        }


def test_a_changed_text_is_the_users_in_the_language_of_the_form(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, lilies: Wikidata
) -> None:
    english = {"title": "Sunset", "language": "en"}
    with dutch_form(
        browser, art_root, tmp_path, museum, english, wikidata=lilies, sources={}
    ) as page:
        look_up(page, "Waterlelies")
        result(page, "Waterlelies", "Opzoeken").click()
        button(page, "Deze titel gebruiken").click()
        text(page, "Titel").fill("Waterlelies bij avond")
        button(page, SAVE).click()
        assert in_both(page) == {
            "nl": ("Waterlelies bij avond", "Jij"),
            "en": ("Sunset", "You"),
        }


def test_texts_are_compared_in_the_same_language(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """And tags and styles by what the user calls them."""
    museum.answers["/search"] = {"data": [ENGLISH_BEDROOM]}
    english = {"title": "The Bedroom", "tags": ["harbour"], "language": "en"}
    dutch = {"title": "De slaapkamer", "style": "Baroque", "language": "nl"}
    with dutch_form(browser, art_root, tmp_path, museum, english, dutch) as page:
        button(page, LOOK_UP).click()
        result(page, "The Bedroom", "Opzoeken").click()
        expect(button(page, "Deze kunstenaar gebruiken")).to_be_visible()
        for use in ("Deze titel gebruiken", "Deze stijl gebruiken"):
            expect(button(page, use)).to_have_count(0)
        expect(page.get_by_role("button", name="Tag haven toevoegen")).to_have_count(0)


def test_a_found_tag_is_called_as_the_user_does(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    museum.answers["/search"] = {"data": [ENGLISH_BEDROOM]}
    with dutch_form(browser, art_root, tmp_path, museum) as page:
        button(page, LOOK_UP).click()
        result(page, "The Bedroom", "Opzoeken").click()
        button(page, "Tag haven toevoegen").click()
        expect(button(page, "Tag haven weghalen")).to_be_visible()
        expect(fill_box(page)).to_contain_text("1 tag")
        button(page, SAVE).click()
        assert title(page) == "Sunset One"
        works = page.request.get("/api/art?tag=haven").json()["items"]
        assert [one["tags"] for one in works] == [["haven"]]


def test_the_results_follow_a_switch_and_the_form_does_not(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, lilies: Wikidata
) -> None:
    with dutch_form(
        browser, art_root, tmp_path, museum, wikidata=lilies, sources={}
    ) as page:
        look_up(page, "Waterlelies")
        result(page, "Waterlelies", "Opzoeken").click()
        speak(page, "en")
        expect(result(page, "Water Lilies")).to_have_count(1)
        expect(result(page, "Waterlelies")).to_have_count(0)
        expect(found_value(page, "Use this title")).to_have_text("WaterleliesIn Dutch")

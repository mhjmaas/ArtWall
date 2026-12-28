"""Browser coverage for the form with an artwork's details in another language."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, Route, expect

from pages.detail import opened_artwork
from pages.edit_form import button, stored
from pages.language import speak, words_in
from pages.lookup_panel import opened_lookup_form
from support.fake_source import Museum
from support.files import describe_sunset

TITLE = "Vincent van Gogh The bedroom"
DUTCH = {
    "title": "Titel",
    "year": "Jaar",
    "artist": "Kunstenaar",
    "style": "Stijl",
}


@contextmanager
def in_dutch(browser: Browser, root: Path, tmp_path: Path) -> Iterator[Page]:
    """Open the form of Sunset One on a page in Dutch."""
    with opened_artwork(
        browser, root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        button(page, "Bewerken").click()
        yield page


def the_form(page: Page) -> Locator:
    return page.get_by_role("region", name="Gegevens bewerken")


def field(page: Page, name: str) -> Locator:
    return the_form(page).get_by_label(DUTCH[name], exact=True)


def test_every_problem_stands_at_its_field(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """With its values, whether the form or the server found it."""
    with in_dutch(browser, art_root, tmp_path) as page:
        field(page, "title").fill("x" * 501)
        field(page, "year").fill("18th")
        field(page, "style").fill("Doodles")
        the_form(page).locator("textarea").fill("x" * 10_001)
        the_form(page).get_by_placeholder("Tag toevoegen").fill("x" * 101)
        button(page, "Opslaan").click()

        problems = the_form(page).locator(".edit-problem")
        expect(problems).to_have_text(
            [
                "Gebruik hoogstens 500 tekens.",
                "Gebruik een heel getal van 1 tot en met 2100.",
                "Kies een stijl uit de lijst, of geen.",
                "Gebruik hoogstens 10.000 tekens.",
                "Gebruik hoogstens 100 tekens voor een naam.",
            ]
        )

        def refuse(route: Route) -> None:
            refused = [
                {
                    "loc": ["body", "artist"],
                    "type": "details",
                    "code": "characters-not-shown",
                    "values": {},
                }
            ]
            if route.request.method == "PATCH":
                route.fulfill(status=422, json={"detail": refused})
            else:
                route.fallback()

        page.reload(wait_until="domcontentloaded")
        button(page, "Bewerken").click()
        button(page, "Niet bewaren").click()
        page.route("**/api/art/*", refuse)
        field(page, "artist").fill("Ada")
        button(page, "Opslaan").click()
        expect(problems).to_have_text(
            ["Haal de tekens weg die niet getoond kunnen worden."]
        )
        expect(field(page, "artist")).to_have_accessible_description(
            "Haal de tekens weg die niet getoond kunnen worden. Van: Jij"
        )


def test_in_dutch_no_english_is_left(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """In the form, the question before leaving it, and that about a draft."""
    with in_dutch(browser, art_root, tmp_path) as page:
        said = words_in(page.locator(".edit-form"))
        field(page, "title").fill("Boten")
        said |= words_in(page.locator(".edit-form"))
        button(page, "Annuleren").click()
        said |= words_in(page.get_by_role("alertdialog"))
        button(page, "Verder bewerken").click()
        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")
        button(page, "Bewerken").click()
        said |= words_in(page.get_by_role("alertdialog"))

        assert said == {
            "Gegevens bewerken",
            "Opzoeken",
            "Soort",
            "Van:",
            "De map",
            "Kunst",
            "AI-afbeelding",
            "Overig",
            "Overig, zoals de map",
            "Titel",
            "Je bestand",
            "Jij",
            "Jaar",
            "Onbekend",
            "Kunstenaar",
            "Stijl",
            "Nog geen stijl",
            "Beschrijving",
            "Wat is het weten waard over dit werk?",
            "Tags",
            "Tag toevoegen",
            "Collecties",
            "Aan een collectie toevoegen",
            "Alleen in Artwall opgeslagen. Je bestand verandert nooit.",
            "Annuleren",
            "Opslaan",
            "Nog geen wijzigingen",
            "1 wijziging",
            ", nog niet opgeslagen",
            "Weggaan zonder op te slaan?",
            "1 wijziging niet opgeslagen",
            "Verder bewerken",
            "Niet opslaan",
            "Verdergaan met je wijzigingen?",
            "Je hebt hier eerder 1 wijziging gemaakt, en die niet opgeslagen.",
            "Verdergaan",
            "Niet bewaren",
        }


@pytest.mark.parametrize("width", [390, 1440])
def test_a_found_year_has_its_button_below_it_where_the_words_are_long(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, width: int
) -> None:
    """In English the button stands beside the year, as it always did."""
    describe_sunset(art_root, title=TITLE)
    screen = {"width": width, "height": 900}
    with opened_lookup_form(
        browser, art_root, tmp_path, museum, screen=screen, link_title=TITLE
    ) as page:
        assert _button_is_below(page, "Look it up", "The Bedroom", "Year") is False
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        button(page, "Bewerken").click()
        assert _button_is_below(page, "Opzoeken", "The Bedroom", "Jaar") is True
        overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert overflow <= 0
        expect(page.locator(".fill-box")).to_contain_text(
            "Museum heeft 5 waarden die anders zijn dan die van jou."
        )


def _button_is_below(page: Page, look_up: str, result: str, year: str) -> bool:
    """Look the work up, and tell whether the button to use the year is below it."""
    button(page, look_up).click()
    page.locator(".result-pick", has_text=result).click()
    row = page.locator(".edit-field", has=page.get_by_label(year, exact=True)).locator(
        ".found-value"
    )
    words = row.locator(".found-text").bounding_box()
    use = row.locator("button").bounding_box()
    assert words and use
    frame = row.bounding_box()
    assert frame and use["x"] + use["width"] <= frame["x"] + frame["width"]
    return use["y"] >= words["y"] + words["height"]


def test_a_draft_of_an_older_artwall_keeps_where_its_values_came_from(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """It kept the name of the source, in place of an origin."""
    describe_sunset(art_root, title=TITLE)
    with opened_lookup_form(
        browser, art_root, tmp_path, museum, link_title=TITLE
    ) as page:
        button(page, "Look it up").click()
        page.locator(".result-pick").first.click()
        button(page, "Use this artist").click()
        page.evaluate(
            """(id) => {
                const key = `artwall-draft:${id}`;
                const kept = localStorage.getItem(key);
                const older = kept.replaceAll(
                    '"origin":{"type":"source","name":"Museum"}', '"source":"Museum"');
                if (older === kept) throw new Error(kept);
                localStorage.setItem(key, older);
            }""",
            stored(page)["id"],
        )
        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")
        button(page, "Edit").click()
        button(page, "Go on").click()

        expect(page.locator(".found-source")).to_have_text("From Museum")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        origin = stored(page)["origins"]["artist"]
        assert json.dumps(origin).count("Museum") == 1

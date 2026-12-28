"""Browser coverage for the first-time setup and the menu of Settings in another
language."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.first_setup import first_visit, go_to, heading, ledge, panel, whole_setup
from pages.language import speak, words_in
from pages.setup import note_of_part, opened_setup, the_way_up, words_on_ledge

STEPS = {
    "language": {
        "Welke taal wil je gebruiken?",
        "Je kunt dit later veranderen in Instellingen.",
        "Voor alles in Artwall, en voor wat de Curator schrijft.",
        "Stap 1 van 7",
        "Volgende",
    },
    "folders": {
        "In welke mappen zit kunst?",
        "Artwall vond 3 afbeeldingen. Markeer de mappen met kunst, of alles in één keer.",
        (
            "Al het andere telt als overig. Het hangt ook aan je muur, maar de Curator"
            " kijkt er nooit naar."
        ),
        "Stap 2 van 7",
        "Terug",
        "Volgende",
        "Later afmaken",
    },
    "frame": {
        "Heb je een Frame-tv?",
        (
            "Je kunt dit overslaan. Je muur werkt ook zonder tv, en je kunt er later een"
            " verbinden in Instellingen."
        ),
        "Je Frame",
        "Stap 3 van 7",
        "Terug",
        "Nu overslaan",
    },
    "model": {
        "Wie doet het werk?",
        "Het model van de Curator",
        "Stap 4 van 7",
        "Nu overslaan",
    },
    "sources": {
        "Waar komen gegevens vandaan?",
        "Bronnen om in te zoeken",
        "Artwall zoekt van boven naar beneden. Je kunt later andere toevoegen.",
        "Stap 5 van 7",
    },
    "lists": {
        "Hoe wil je het indelen?",
        "Begin met deze stijlen en tags, en voeg je eigen collecties toe.",
        "Waarin je kunst is ingedeeld",
        "Stap 6 van 7",
    },
}


def test_in_dutch_each_step_asks_its_question(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        speak(page, "nl")
        for step, words in STEPS.items():
            go_to(page, step)
            expect(ledge(page).get_by_role("status")).to_contain_text("Stap")
            panel(page).get_by_role("heading").first.wait_for()
            shown = words_in(whole_setup(page))
            assert words <= shown, words - shown


def test_in_dutch_the_last_step_leaves_no_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        speak(page, "nl")
        go_to(page, "ready")
        rows = page.get_by_role("list", name="Je setup").get_by_role("listitem")
        expect(rows).to_have_count(6)
        expect(rows.nth(4)).to_contain_text("stijlen, ")
        expect(rows.nth(5)).to_contain_text("Wikidata")
        texts = words_in(whole_setup(page))
        counted = {one for one in texts if "stijlen, " in one or "Wikidata" in one}
        assert texts - counted == {
            "Artwall",
            "Stap 7 van 7",
            "Je muur is klaar",
            "Je kunt dit later allemaal veranderen in Instellingen.",
            (
                "Nieuwe kunst? Voeg die toe vanaf de muur, of kopieer die naar je"
                " kunstmap."
            ),
            "Later afmaken",
            "Klaar om te beginnen",
            "Je setup",
            "Taal",
            "Nederlands",
            "Taal wijzigen",
            "Kunst",
            "0 werken",
            "Frame",
            "Model",
            "Niet verbonden",
            "Lijsten",
            "Bronnen",
            "Wijzigen",
            "Kunst wijzigen",
            "Frame wijzigen",
            "Model wijzigen",
            "Lijsten wijzigen",
            "Bronnen wijzigen",
            "Zonder model kun je gegevens zelf bewerken en opzoeken.",
            "Naar de muur",
            "Terug",
        }


def test_in_dutch_the_setup_without_art_leaves_no_english(
    browser: Browser, tmp_path: Path
) -> None:
    (tmp_path / "art").mkdir()
    with first_visit(browser, tmp_path / "art", tmp_path / "data") as page:
        speak(page, "nl")
        go_to(page, "folders")
        expect(heading(page)).to_have_text("Je kunstmap is nog leeg")
        assert words_in(panel(page)) == {
            "Begin met je eerste afbeelding",
            "Van dit apparaat",
            (
                "Een foto of afbeelding die je hebt. Je kunt hem bijsnijden voor je"
                " Frame en zeggen wat het is."
            ),
            "Afbeelding toevoegen",
            "Uit je kunstmap",
            (
                "Kopieer je kunst erheen. Artwall merkt dat vanzelf, en dan markeer je"
                " hier de mappen."
            ),
            "Nog geen afbeeldingen",
            "Had je hier kunst verwacht?",
            (
                "Kijk eerst of de schijf met je kunst is aangesloten, voordat je iets"
                " toevoegt."
            ),
            "Terug",
            "Nu overslaan",
        }


def test_in_dutch_what_could_not_be_kept_is_told(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data") as page:
        speak(page, "nl")
        page.request.put("/api/first-setup/step", data={"step": "ready"})
        gone = {"code": "no-model", "values": {}}
        page.route(
            "**/api/first-setup/finish",
            lambda route: route.fulfill(status=409, json={"detail": gone}),
        )
        page.goto("/first-setup", wait_until="domcontentloaded")
        page.get_by_role("button", name="Naar de muur").click()
        expect(page.get_by_role("alert")).to_have_text(
            "Verbind eerst het model van de Curator."
        )


@pytest.mark.parametrize("width", [390, 1440])
def test_in_dutch_the_menu_of_settings_leaves_no_english(
    browser: Browser, art_root: Path, tmp_path: Path, width: int
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        speak(page, "nl")
        page.set_viewport_size({"width": width, "height": 900})
        page.goto("/setup", wait_until="domcontentloaded")
        menu = page.get_by_role("navigation", name="Instellingen")
        expect(menu).to_contain_text("Uit")
        assert words_in(menu) == {
            "Instellingen",
            "Mappen",
            "Wat kunst is, en wat niet",
            "Stijlen, tags en collecties",
            "Waarin de Curator alles indeelt",
            "Bronnen voor gegevens",
            sources_in_use(page),
            "Je Frames",
            "Model van de Curator",
            "Niet verbonden",
            "Logboek van de Curator",
            "Uit",
            "Taal",
            # In English too, for somebody who cannot read the rest.
            "Language",
            "Nederlands",
            "Opnieuw beginnen",
            "Met een lege catalogus",
        }
        if width == 1440:
            expect(words_on_ledge(page)).to_have_text(
                "Wijzigingen worden meteen opgeslagen."
            )
        else:
            menu.get_by_role("button", name="Logboek van de Curator").click()
            expect(the_way_up(page)).to_have_text("Instellingen")


def sources_in_use(page: Page) -> str:
    """Return how many sources the menu tells are in use."""
    note = note_of_part(page, "sources")
    expect(note).to_contain_text("in gebruik")
    return note.inner_text()

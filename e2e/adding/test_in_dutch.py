"""Browser coverage for adding a picture in another language. The names of folders and
files stay as they are on the disk."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, FilePayload, Page, Route, expect

from pages.adding import told_picture, wall_to_add_to
from pages.dropping import Drag, drop, middle, on_disk
from pages.edit_form import button
from pages.known_pictures import DAWN, same_file
from pages.language import speak, words_in
from pages.wall import wait_for_artwork

LABEL = ".adding-label"
FORM = ".adding-work"


@contextmanager
def in_dutch(browser: Browser, art_root: Path, tmp_path: Path) -> Iterator[Page]:
    """Open the wall of a fresh server on a page in Dutch."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def add(page: Page, chosen: FilePayload) -> None:
    with page.expect_file_chooser() as opened:
        page.locator(".wall-tools").get_by_role(
            "button", name="Afbeelding toevoegen"
        ).click()
    opened.value.set_files(chosen)
    page.locator(LABEL).wait_for()


def test_in_dutch_both_steps_leave_no_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with in_dutch(browser, art_root, tmp_path) as page:
        add(page, told_picture("Op zee", "Ada Schilder", "boten"))
        label = page.locator(LABEL)
        expect(label).to_contain_text("Er valt niets weg.")
        assert words_in(page.locator(".adding-page")) == {
            "Terug naar de muur",
            "Muur",
            "Stap 1 van 2",
            "Je afbeelding",
            "Wat Artwall bewaart",
            "Hele afbeelding",
            "Bijsnijden tot 16:9",
            (
                "Er valt niets weg. Op de Frame begint de afbeelding met een"
                " passe-partout."
            ),
            (
                "De afbeelding heeft 1.200 × 900 pixels, en de Frame toont er"
                " 3.840 × 2.160. Daar kan het wat onscherp zijn."
            ),
            "Annuleren",
            "Volgende",
        }

        label.get_by_text("Bijsnijden tot 16:9").click()
        expect(label.locator(".crop-left")).to_have_text(
            "Driekwart van de afbeelding is over."
        )
        button(page, "Inzoomen").click()
        slider = page.get_by_role("slider", name="Zoom")
        expect(slider).to_have_attribute("aria-valuetext", "1,3 keer")
        expect(label).to_contain_text("Sleep de afbeelding om die te verplaatsen.")
        assert {"Opnieuw beginnen", "Uitzoomen"} <= words_in(label)
        expect(page.get_by_role("application")).to_have_accessible_name(
            "De uitsnede. Verplaats die met de pijltjestoetsen, zoom met plus en min,"
            " en begin opnieuw met 0."
        )

        button(page, "Volgende").click()
        form = page.locator(FORM)
        expect(form.locator(".file-to-be")).to_contain_text("Ada Schilder - Op zee")
        expect(form.get_by_role("group", name="Opgeslagen als")).to_contain_text(
            "Een nieuwe JPEG van"
        )
        expect(form).to_contain_text("De datum van de foto gaat niet mee.")
        assert {"Gegevens", "Map", "Kies een map", "Terug", "Toevoegen"} <= words_in(
            form
        )
        button(page, "Toevoegen").click()
        expect(form).to_contain_text("Kies eerst een map.")
        page.get_by_role("link", name="Terug naar de muur").click()
        expect(page.get_by_role("alertdialog")).to_have_text(
            "Weggaan zonder toe te voegen?Je uitsnede wordt niet bewaard.WeggaanBlijven"
        )


def test_in_dutch_choosing_a_folder_and_adding_leave_no_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with in_dutch(browser, art_root, tmp_path) as page:
        add(page, told_picture("Op zee", "Ada Schilder", "boten"))
        button(page, "Volgende").click()
        form = page.locator(FORM)
        form.locator(".folder-button").click()
        choice = page.get_by_role("region", name="Kies een map")
        choice.locator(".folder-choice", has_text="Albums").wait_for()
        assert words_in(choice) - {"Albums", "Nested"} == {
            "Kies een map",
            "Zoek een map",
            "Mappen",
            "Nieuwe map",
            "Nieuwe map in je kunstmap",
            "Je kunstmap zelf",
            "Werken hierin hangen zonder kopje",
            "Geen markering",
            "Mappen in Albums tonen",
            "Annuleren",
            "Deze map gebruiken",
        }
        choice.get_by_label("Zoek een map").fill("bestaat niet")
        expect(choice).to_contain_text("Er is geen map die “bestaat niet” heet.")
        choice.get_by_label("Zoek een map").fill("")

        choice.get_by_role("button", name="Nieuwe map in je kunstmap").click()
        name = choice.get_by_label("Naam van de nieuwe map")
        under = choice.locator(".new-folder .adding-say")
        expect(under).to_have_text(
            "In je kunstmap. De map wordt gemaakt als je de afbeelding toevoegt."
        )
        for typed, words in {
            "thumbs": (
                "Artwall slaat mappen met deze naam over, dus de afbeelding zou nooit"
                " hangen. Kies een andere naam."
            ),
            "???": "Een map kan niet zo heten. Gebruik letters of cijfers.",
            "albums": "“Albums” is er al, dus de afbeelding komt in die map.",
            "AC/DC": "De map gaat “AC-DC” heten.",
        }.items():
            name.fill(typed)
            expect(under).to_have_text(words)
        button(page, "Deze map gebruiken").click()

        expect(
            form.get_by_role("group", name="Wat zit er in deze map?")
        ).to_be_visible()
        expect(form).to_contain_text(
            "Een nieuwe map. Die wordt gemaakt als je de afbeelding toevoegt."
        )
        expect(form).to_contain_text("Dit geldt ook voor alles wat je er later in zet.")
        button(page, "Toevoegen").click()
        expect(form.get_by_role("alert")).to_have_text("Kies wat er in deze map zit.")
        form.get_by_role("button", name="Kunst", exact=True).click()
        button(page, "Toevoegen").click()
        expect(page.locator(".added-card")).to_have_text(
            "Toegevoegd aan “AC-DC”Nog een afbeelding toevoegen"
        )


def test_in_dutch_what_is_refused_is_told_with_its_values(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """By the server at the first step, and by the folder at the second."""
    with in_dutch(browser, art_root, tmp_path) as page:
        add(page, {"name": "Notes.txt", "mimeType": "", "buffer": b"No picture"})
        label = page.locator(LABEL)
        expect(label.get_by_role("alert")).to_have_text(
            "Artwall kan dit bestand niet lezenKies een JPEG, PNG, WebP, TIFF, GIF of"
            " BMP.Notes.txt"
        )
        with page.expect_file_chooser() as opened:
            button(page, "Een andere kiezen").click()
        opened.value.set_files(told_picture("Op zee", "Ada Schilder", "boten"))
        button(page, "Volgende").click()
        form = page.locator(FORM)
        form.locator(".folder-button").click()
        page.locator(".folder-choice", has_text="Albums").click()
        button(page, "Deze map gebruiken").click()
        expect(form).to_contain_text(
            "Deze map is nog door niemand gemarkeerd, dus zeg wat deze afbeelding is."
        )
        form.get_by_role("button", name="Kunst", exact=True).click()

        def full(route: Route) -> None:
            detail = {"code": "folder-full", "values": {"folder": "Albums/Nested"}}
            route.fulfill(status=507, json={"detail": detail})

        page.route("**/save", full)
        button(page, "Toevoegen").click()
        expect(form).to_contain_text(
            "De schijf met “Nested” is vol. Maak ruimte en probeer het opnieuw, of kies"
            " een map op een andere schijf."
        )
        expect(form).to_contain_text("Nog niet toegevoegd.")
        page.unroute("**/save")
        page.route("**/save", lambda route: route.abort())
        button(page, "Opnieuw proberen").click()
        expect(form).to_contain_text("De verbinding viel weg voordat Artwall kon")
        expect(form).to_contain_text("Nog geen antwoord.")


def test_in_dutch_a_picture_that_hangs_and_one_from_before(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with in_dutch(browser, art_root, tmp_path) as page:
        add(page, same_file(art_root, DAWN))
        label = page.locator(LABEL)
        expect(label.locator(".known-note")).to_contain_text(
            "Deze afbeelding hangt al aan je muurArtwall voegt niets dubbel toe. Je kunt"
            " er wel een uitsnede van toevoegen."
        )
        expect(page.get_by_role("link", name="Werk openen")).to_be_visible()
        label.get_by_text("Bijsnijden tot 16:9").click()
        expect(label.locator(".known-note")).to_contain_text(
            "De uitsnede komt ernaast te hangen, als eigen werk."
        )
        expect(label.get_by_role("link", name="Openen")).to_be_visible()

        page.once("dialog", lambda one: one.accept())
        page.reload(wait_until="domcontentloaded")
        expect(page.get_by_role("alertdialog")).to_have_text(
            "Hiermee verdergaan?Je hebt deze afbeelding net gekozen."
            "Niet gebruikenVerdergaan"
        )


@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
def test_in_dutch_dropping_and_a_folder_that_is_only_read(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with in_dutch(browser, art_root, tmp_path) as page:
        chosen = told_picture("Op zee", "Ada Schilder", "boten")
        paths = on_disk(tmp_path / "away", chosen, {**chosen, "name": "Two.jpg"})
        at = middle(page.locator("main"))
        drag = Drag(page, *paths)
        drag.move(*at)
        expect(page.locator(".drop-words")).to_have_text(
            "Laat los om dit aan je muur toe te voegen"
            "Eén afbeelding tegelijk: JPEG, PNG, WebP, TIFF, GIF of BMP."
        )
        drag.drop(*at)
        expect(
            page.get_by_text("Artwall voegt één afbeelding tegelijk toe.")
        ).to_be_visible()

        art_root.chmod(0o555)
        try:
            with page.expect_response("**/api/pictures-to-add/art-folder"):
                page.reload(wait_until="domcontentloaded")
            wait_for_artwork(page)
            drop(page, paths[:1], at)
            label = page.locator(LABEL)
            expect(label).to_contain_text("Artwall kan je kunstmap alleen lezen")
            assert words_in(label) == {
                "Je afbeelding",
                "Artwall kan je kunstmap alleen lezen",
                (
                    "Artwall kan pas afbeeldingen toevoegen als het daar ook mag"
                    " schrijven."
                ),
                (
                    "Geef de gebruiker die Artwall uitvoert toestemming om in de map te"
                    " schrijven."
                ),
                (
                    "Haal in Docker ook “read_only” of “readonly” weg bij de kunstmap,"
                    " en start Artwall opnieuw."
                ),
                "Annuleren",
                "Opnieuw proberen",
            }
        finally:
            art_root.chmod(0o755)

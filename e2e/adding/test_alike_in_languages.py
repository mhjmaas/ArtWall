"""Using the details of a work that hangs already, when its texts are in several
languages."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.adding import add_button, choose, choose_folder, plus
from pages.alike import HARBOR, other_file, wall_with_paintings
from pages.edit_form import button, stored, text
from pages.known_pictures import describe
from pages.language import speak
from pages.lookup_panel import filled_from

ADD_IN_DUTCH = "Afbeelding toevoegen"
USE_ITS_DETAILS = "Gegevens overnemen"


def test_its_texts_come_in_every_language_as_the_form_shows_them(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The form goes on in Dutch once Artwall is switched, and a text that is only there
    in English says so."""
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        describe(page, HARBOR, title="The Harbor", description="Boats.", language="en")
        describe(page, HARBOR, title="De haven", language="nl")
        speak(page, "nl")
        choose(page, plus(page, ADD_IN_DUTCH), other_file())
        button(page, USE_ITS_DETAILS).click()
        button(page, "Volgende").click()
        expect(text(page, "Titel")).to_have_value("De haven")
        expect(filled_from(page, "Titel ongedaan maken")).to_have_text("Van jou")
        expect(filled_from(page, "Beschrijving ongedaan maken")).to_have_text(
            "Van jou, in het Engels"
        )

        speak(page, "en")
        expect(text(page, "Title")).to_have_value("De haven")
        expect(filled_from(page, "Undo title")).to_have_text("From you, in Dutch")
        choose_folder(page, "Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()

        assert titles(page) == {"en": "The Harbor", "nl": "De haven"}
        work = stored(page)
        assert work["description"] == "Boats."
        assert work["texts"]["description"]["language"] == "en"
        assert work["origins"]["title"] == {"type": "user"}


def test_a_dutch_title_that_was_typed_is_not_replaced_by_an_english_one(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        describe(page, HARBOR, title="The Harbor", year=1931, language="en")
        speak(page, "nl")
        choose(page, plus(page, ADD_IN_DUTCH), other_file())
        button(page, "Volgende").click()
        text(page, "Titel").fill("Mijn haven")
        button(page, USE_ITS_DETAILS).click()
        expect(text(page, "Jaar")).to_have_value("1931")
        expect(text(page, "Titel")).to_have_value("Mijn haven")


def titles(page: Page) -> dict[str, str]:
    """Return the titles of the work that was added, by language."""
    found: dict[str, str] = stored(page)["texts"]["title"]["by_language"]
    return found

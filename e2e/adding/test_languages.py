"""Browser coverage for a picture whose form was begun in another language than the one
that Artwall is in when it is added."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose,
    choose_folder,
    go_on,
    mark,
    plus,
    saved_as,
    told_picture,
    wall_to_add_to,
)
from pages.edit_form import button, origin_of_title, stored, text
from pages.kept_picture import go_away, kept, titled, wait_until_kept
from pages.known_pictures import BLUE_RAY, describe, lose
from pages.language import speak

IN_ENGLISH = {
    "title": "The Harbour",
    "tags": ["harbour", "evening"],
    "language": "en",
}


ADD_IN_DUTCH = "Afbeelding toevoegen"


def to_second_step(page: Page) -> None:
    """Go on to the details of the picture, on a page in Dutch."""
    button(page, "Volgende").click()
    expect(text(page, "Titel")).to_be_visible()


def go_on_in_english(page: Page) -> None:
    """Leave the page, switch to English, and go on with the picture."""
    go_away(page)
    speak(page, "en")
    page.reload(wait_until="domcontentloaded")
    plus(page).click()
    answer(page, "Go on")


def test_a_picture_that_was_begun_in_dutch_is_saved_as_dutch(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        speak(page, "nl")
        chosen = told_picture("At Sea", "Ada Painter", "boats")
        choose(page, plus(page, ADD_IN_DUTCH), chosen)
        to_second_step(page)
        # Nobody knows the language of what the file tells.
        expect(origin_of_title(page)).to_have_text("Van: Je bestand")
        text(page, "Titel").fill("Op zee")
        wait_until_kept(page, titled("Op zee"))

        go_on_in_english(page)

        expect(text(page, "Title")).to_have_value("Op zee")
        expect(origin_of_title(page)).to_have_text("From: You, in Dutch")
        expect(saved_as(page)).to_have_text("Ada Painter - Op zee.jpg")
        choose_folder(page, "Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        work = stored(page)
        assert work["texts"]["title"]["language"] == "nl"
        assert work["texts"]["title"]["others"] == ["und"]
        assert work["filename"] == "Ada Painter - Op zee.jpg"


def test_a_picture_that_an_older_artwall_kept_is_in_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, told_picture("At Sea", "Ada Painter", "boats"))
        go_on(page)
        text(page, "Title").fill("On the sea")
        wait_until_kept(page, titled("On the sea"))
        assert kept(page)["language"] == "en"
        go_away(page)
        # What is undefined is left out.
        page.evaluate(
            """() => {
                const key = "artwall-picture-to-add";
                const { language, ...older } = JSON.parse(localStorage.getItem(key));
                localStorage.setItem(key, JSON.stringify(older));
            }"""
        )
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        plus(page, ADD_IN_DUTCH).click()
        answer(page, "Verdergaan")
        expect(origin_of_title(page)).to_have_text("Van: Jij, in het Engels")


def test_a_work_that_comes_back_is_in_the_language_of_its_form(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """With its Dutch title, and without the tag that was taken off by its Dutch name."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        describe(page, BLUE_RAY, **IN_ENGLISH)
        describe(page, BLUE_RAY, title="De haven", language="nl")
        speak(page, "nl")
        choose(page, plus(page, ADD_IN_DUTCH), lose(page, art_root, BLUE_RAY))
        to_second_step(page)
        expect(text(page, "Titel")).to_have_value("De haven")
        button(page, "Tag haven weghalen").click()
        text(page, "Beschrijving").fill("Een haven bij avond.")
        wait_until_kept(page, lambda one: one["form"]["draft"]["tags"] == ["avond"])

        go_on_in_english(page)

        expect(text(page, "Title")).to_have_value("De haven")
        expect(origin_of_title(page)).to_have_text("From: You, in Dutch")
        expect(button(page, "Remove tag evening")).to_be_visible()
        expect(button(page, "Remove tag harbour")).to_have_count(0)
        add_button(page).click()
        expect(page.get_by_text("It is back, in “Nested”")).to_be_visible()
        work = stored(page)
        assert (work["title"], work["tags"]) == ("The Harbour", ["evening"])
        assert work["texts"]["description"]["language"] == "nl"
        speak(page, "nl")
        expect(page.get_by_role("heading", level=1)).to_have_text("De haven")

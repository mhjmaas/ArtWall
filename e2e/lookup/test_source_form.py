"""Browser coverage for how Artwall reads a source, which is saved by hand: adding a
source, changing and removing it, its key, and what is not accepted."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.card_foot import foot, page_ledge
from pages.edit_form import button, count, question, text
from pages.setup import open_part, title
from pages.sources import (
    ADD,
    CHICAGO,
    CLEVELAND,
    LIMITS,
    OVERVIEW,
    READING,
    REMOVE,
    RIJKSMUSEUM,
    STARTING,
    WIKIDATA,
    add_source,
    entry,
    fill_in,
    fold,
    names,
    open_reading,
    open_source,
    opened_sources,
    problems,
    report,
    row,
    stored_source,
)
from support.fake_source import BEDROOM, Museum, open_museum
from support.folder_walls import DESKTOP, PHONE, SMALL_PHONE, TABLET

KEY = "API key, if it needs one"
SECRET = "s3cret-key-of-the-user"


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_source_is_tried_added_changed_and_removed(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    """A test needs no saving, and the overview follows everything else."""
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        row(page, ADD).click()
        expect(title(page)).to_have_text("New source")
        expect(text(page, "Name")).to_be_focused()
        expect(fold(page, LIMITS)).to_have_count(0)
        expect(count(page).last).to_have_text("Its key stays on your Artwall server.")
        fill_in(page, museum)
        button(page, "Test source").click()
        expect(report(page)).to_have_text(
            "It works. First result: The Bedroom, Vincent van Gogh, 1889."
        )
        expect(report(page)).to_be_in_viewport()
        # It was about what was in the form before.
        text(page, "Title").fill("titel")
        expect(report(page)).to_have_text("")
        button(page, "Test source").click()
        expect(report(page)).to_contain_text("no result has a title at “titel”")
        text(page, "Title").fill("title")
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        button(page, "Add source").click()
        expect(title(page)).to_have_text(OVERVIEW)
        expect(names(page)).to_have_text([*STARTING, "Museum", ADD])
        expect(entry(page, "Museum").locator("small")).to_have_text("Added by you")
        expect(count(page)).to_have_text("Source added.")

        open_reading(page, "Museum")
        expect(page.get_by_text("You added this one.")).to_be_visible()
        text(page, "Name").fill("Our museum")
        page.keyboard.press("Enter")
        expect(title(page)).to_have_text("Our museum")
        expect(count(page)).to_have_text("Source saved.")

        button(page, REMOVE).click()
        asked = page.get_by_role("alertdialog", name="Remove Our museum?")
        expect(asked.get_by_role("button", name="Keep it")).to_be_focused()
        page.keyboard.press("Escape")
        expect(asked).to_have_count(0)
        # What was typed since goes with it, unasked.
        text(page, "Name").fill("Typed")
        button(page, REMOVE).click()
        asked.get_by_role("button", name="Remove").click()
        expect(title(page)).to_have_text(OVERVIEW)
        expect(names(page)).to_have_text([*STARTING, ADD])
        expect(count(page)).to_have_text("Our museum removed.")
        expect(title(page)).to_be_focused()
        expect(question(page)).to_have_count(0)
        open_part(page, "Curator’s log")
        open_part(page, "Metadata sources")
        expect(count(page)).to_have_text("Changes are saved as you make them.")

        row(page, "Wikipedia").click()
        page.go_back()
        expect(title(page)).to_have_text(OVERVIEW)
        for name in (CHICAGO, "The Met", CLEVELAND):
            open_source(page, name)
            button(page, REMOVE).click()
            page.get_by_role("alertdialog").get_by_role("button", name="Remove").click()
            expect(row(page, name)).to_have_count(0)
        expect(names(page)).to_have_text([WIKIDATA, RIJKSMUSEUM, ADD])


def test_what_is_saved_by_hand_has_a_foot_while_it_differs(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The ledge does not say that it is saved already then."""
    saved = "Changes are saved as you make them."
    with opened_sources(browser, art_root, tmp_path) as page:
        open_reading(page, CHICAGO)
        expect(foot(page)).to_have_count(0)
        expect(page_ledge(page)).to_contain_text(saved)
        name = text(page, "Name")
        name.fill("Chicago")
        expect(foot(page)).to_contain_text("1 change")
        expect(foot(page).get_by_role("button")).to_have_text(["Cancel", "Save source"])
        expect(page_ledge(page)).not_to_contain_text(saved)

        name.fill(CHICAGO)
        expect(foot(page)).to_have_count(0)
        # Also when the page was loaded here.
        page.reload()
        fold(page, READING).click()
        name.fill("Chicago")
        button(page, "Cancel").click()
        expect(name).to_have_value(CHICAGO)
        expect(foot(page)).to_have_count(0)
        expect(title(page)).to_be_focused()

        name.fill("Chicago")
        button(page, "Save source").click()
        expect(title(page)).to_have_text("Chicago")
        expect(foot(page)).to_have_count(0)
        assert stored_source(page, "Chicago")["id"] == "art-institute-of-chicago"


def test_key_is_stored_replaced_and_removed(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The form only tells that there is one, and asks again for another server."""
    with opened_sources(browser, art_root, tmp_path) as page:
        key = text(page, KEY)
        row(page, ADD).click()
        fill_in(page, museum)
        key.fill(SECRET)
        button(page, "Add source").click()
        open_reading(page, "Museum")
        expect(key).to_have_value("")
        expect(key).to_have_attribute("placeholder", "A key is stored")
        assert SECRET not in page.content()

        with open_museum() as other:
            text(page, "Search address").fill(f"{other.base}/search?q={{query}}")
            # It opens by itself for what is not accepted.
            fold(page, READING).click()
            button(page, "Test source").click()
            expect(key).to_be_focused()
            expect(problems(page)).to_contain_text("Enter the key again")
            assert other.requests == []
        text(page, "Search address").fill(f"{museum.base}/search?q={{query}}")
        button(page, "Remove the stored key").click()
        expect(count(page).last).to_contain_text("1 change")
        button(page, "Keep the stored key").click()
        expect(button(page, "Save source")).to_have_count(0)
        button(page, "Remove the stored key").click()
        button(page, "Save source").click()
        expect(key).to_have_attribute("placeholder", "No key needed")
        assert stored_source(page, "Museum")["has_key"] is False


def test_problems_stand_by_their_fields(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The first one gets the focus, and typing takes a problem away."""
    with opened_sources(browser, art_root, tmp_path) as page:
        row(page, ADD).click()
        fill_in(page, museum, name="The Met")
        text(page, "Title").fill("")
        text(page, "Search address").fill("museum.example/{query}")
        button(page, "Add source").click()
        address = text(page, "Search address")
        expect(address).to_be_focused()
        expect(problems(page)).to_have_count(2)
        address.fill(f"{museum.base}/search?q={{query}}")
        expect(problems(page)).to_have_count(1)
        text(page, "Title").fill("title")
        button(page, "Add source").click()
        expect(text(page, "Name")).to_be_focused()
        expect(problems(page)).to_have_text("Another source has this name.")
        text(page, "Words to search for").fill(" ")
        page.keyboard.press("Enter")
        expect(page.get_by_text("Enter words to search for.")).to_be_visible()


def test_a_save_that_fails_keeps_what_was_typed(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        row(page, ADD).click()
        fill_in(page, museum)
        page.route("**/api/sources", lambda route: route.abort())
        button(page, "Add source").click()
        expect(foot(page).get_by_role("alert")).to_contain_text(
            "The source could not be saved."
        )
        expect(text(page, "Name")).to_have_value("Museum")


@pytest.mark.parametrize(
    "screen", [DESKTOP, TABLET, SMALL_PHONE, {"width": 844, "height": 390}]
)
def test_a_long_report_and_the_buttons_fit(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    museum.answers["/search"] = {"data": [{**BEDROOM, "title": "Long words " * 40}]}
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        add_source(page, museum)
        open_reading(page, "Museum")
        text(page, "Name").fill("Other")
        for name in ("Cancel", "Save source"):
            expect(button(page, name)).to_be_in_viewport(ratio=1)
        expect(count(page).last).to_contain_text("1 change")
        # A phone has no room for the way out as well.
        expect(page_ledge(page).get_by_role("link")).to_have_count(
            0 if screen == SMALL_PHONE else 1
        )
        button(page, "Test source").click()
        expect(report(page)).to_contain_text("Long words")
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]


def test_changes_are_saved_while_their_fields_are_folded(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """They unfold for what is not accepted."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_reading(page, CHICAGO)
        text(page, "Name").fill("The Met")
        fold(page, READING).click()
        expect(page.get_by_role("textbox", name="Name", exact=True)).to_have_count(0)
        button(page, "Save source").click()
        expect(problems(page)).to_have_text("Another source has this name.")
        expect(text(page, "Name")).to_be_focused()

        text(page, "Name").fill("Chicago")
        fold(page, READING).click()
        button(page, "Save source").click()
        expect(title(page)).to_have_text("Chicago")
        expect(foot(page)).to_have_count(0)
        assert stored_source(page, "Chicago")["id"] == "art-institute-of-chicago"

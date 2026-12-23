"""Browser coverage for the page with the metadata sources."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, Route, expect

from pages.controls import expect_own_look
from pages.edit_form import button, count, question, text
from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import menu, open_menu
from support.fake_source import BEDROOM, Museum, open_museum
from support.fake_wikidata import open_wikidata
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.server import NOWHERE, running_server
from support.waiting import released, wait_until

SECRET = "s3cret-key-of-the-user"
CHICAGO = "Art Institute of Chicago"
WIKIDATA = "Wikidata"
CLEVELAND = "Cleveland Museum of Art"
RIJKSMUSEUM = "Rijksmuseum"
STARTING = [
    WIKIDATA,
    CHICAGO,
    "The Met",
    CLEVELAND,
    RIJKSMUSEUM,
    "WikiArt",
    "Wikipedia",
]


@contextmanager
def opened_sources(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    screen: dict[str, int] = DESKTOP,
    wikidata: str = NOWHERE,
) -> Iterator[Page]:
    """Open the sources of a fresh server from the menu of the wall."""
    with running_server(art_root, tmp_path / "data", wikidata) as base_url:
        options = {"viewport": screen, "reduced_motion": "reduce"}
        page = browser.new_page(base_url=base_url, **options)
        page.goto("/?q=sunset", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page).get_by_role("link", name="Metadata sources").click()
        heading(page, WIKIDATA).wait_for()
        yield page


def open_chicago(page: Page) -> None:
    """Open the Art Institute, which has all there is to set."""
    row(page, CHICAGO).click()
    heading(page, CHICAGO).wait_for()


def heading(page: Page, name: str) -> Locator:
    """Return the heading of the form."""
    return page.get_by_role("heading", level=2, name=name, exact=True)


def row(page: Page, name: str) -> Locator:
    """Return the button that opens a source."""
    exactly = page.get_by_text(name, exact=True)
    return page.locator("button.source-pick").filter(has=exactly)


def names(page: Page) -> Locator:
    """Return the names of the sources in the list."""
    return page.locator(".source-list ul .source-pick b")


def switch(page: Page, name: str) -> Locator:
    """Return the switch of a source."""
    return page.get_by_role("switch", name=f"Use {name}")


def fill_in(page: Page, museum: Museum, name: str = "Museum") -> None:
    """Fill in a source that the fake museum answers."""
    text(page, "Name").fill(name)
    text(page, "Search address").fill(f"{museum.base}/search?q={{query}}")
    text(page, "Results are listed in").fill("data")
    text(page, "Title").fill("title")
    text(page, "Artist").fill("artist_title")
    text(page, "Year").fill("date_start")


def report(page: Page) -> Locator:
    """Return the words about the last test."""
    return page.locator(".source-report")


def test_page_has_its_own_place_in_the_history(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Back, Forward, a reload, and Escape keep the wall with its filters."""
    with opened_sources(browser, art_root, tmp_path) as page:
        assert page.url.endswith("/sources?q=sunset")
        page.reload()
        heading(page, WIKIDATA).wait_for()
        page.go_back()
        artwork_link(page, "Sunset One").wait_for()
        assert page.url.endswith("/?q=sunset")
        page.go_forward()
        heading(page, WIKIDATA).wait_for()
        page.get_by_role("link", name="Back to the wall").click()
        artwork_link(page, "Sunset One").wait_for()
        page.go_forward()
        heading(page, WIKIDATA).wait_for()
        page.keyboard.press("Escape")
        artwork_link(page, "Sunset One").wait_for()

        page.goto("/sources")
        heading(page, WIKIDATA).wait_for()
        page.get_by_role("link", name="Back to the wall").click()
        artwork_link(page, "Blue Ray").wait_for()


def test_source_is_tried_added_changed_and_removed(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """A test needs no saving, and the list follows everything else."""
    with opened_sources(browser, art_root, tmp_path) as page:
        button(page, "Add a source").click()
        expect(text(page, "Name")).to_be_focused()
        expect(button(page, "Save source")).to_be_disabled()
        fill_in(page, museum)
        expect(count(page)).to_have_text("6 changes, not saved yet")
        button(page, "Test source").click()
        expect(report(page)).to_have_text(
            "It works. First result: The Bedroom, Vincent van Gogh, 1889."
        )
        expect(report(page)).to_be_in_viewport()
        # It was about what was in the form before.
        text(page, "Title").fill("titel")
        expect(report(page)).to_have_text("")
        page.keyboard.press("Tab")
        button(page, "Test source").click()
        expect(report(page)).to_contain_text("no result has a title at “titel”")
        text(page, "Title").fill("title")

        button(page, "Save source").click()
        expect(count(page)).to_have_text("Source saved.")
        heading(page, "Museum").wait_for()
        shown = names(page)
        expect(shown).to_have_text([*STARTING, "Museum"])
        text(page, "Name").fill("Our museum")
        page.keyboard.press("Enter")
        expect(shown).to_have_text([*STARTING, "Our museum"])

        button(page, "Remove").click()
        asked = page.get_by_role("alertdialog", name="Remove Our museum?")
        expect(asked.get_by_role("button", name="Keep it")).to_be_focused()
        page.keyboard.press("Escape")
        expect(asked).to_have_count(0)
        button(page, "Remove").click()
        asked.get_by_role("button", name="Remove").click()
        expect(shown).to_have_text(STARTING)
        expect(count(page)).to_have_text("Our museum removed.")
        for name in (CHICAGO, "The Met", CLEVELAND):
            row(page, name).click()
            heading(page, name).wait_for()
            button(page, "Remove").click()
            page.get_by_role("alertdialog").get_by_role("button", name="Remove").click()
        expect(shown).to_have_text([WIKIDATA, RIJKSMUSEUM, "WikiArt", "Wikipedia"])
        page.reload()
        heading(page, WIKIDATA).wait_for()


def test_switch_saves_at_once(browser: Browser, art_root: Path, tmp_path: Path) -> None:
    """It leaves what is in the form alone, and a failure is told."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_chicago(page)
        text(page, "Name").fill("Chicago")
        switch(page, "The Met").click()
        expect(switch(page, "The Met")).not_to_be_checked()
        switch(page, CHICAGO).press("Space")
        expect(switch(page, CHICAGO)).not_to_be_checked()
        expect(text(page, "Name")).to_have_value("Chicago")
        expect(count(page)).to_have_text("1 change, not saved yet")
        page.route("**/enabled", lambda route: route.abort())
        switch(page, "The Met").click()
        expect(page.get_by_role("alert")).to_contain_text("could not be switched")
        expect(switch(page, "The Met")).not_to_be_checked()
        text(page, "Name").fill(CHICAGO)
        page.reload()
        expect(switch(page, "The Met")).not_to_be_checked()


def test_unsaved_changes_are_not_lost_unasked(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Another source, the wall, Escape, and Back all ask the same question."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_chicago(page)
        name = text(page, "Name")
        name.fill("Typed")
        for leave in (
            lambda: row(page, "The Met").click(),
            lambda: button(page, "Add a source").click(),
            lambda: page.get_by_role("link", name="Back to the wall").click(),
            lambda: name.press("Escape"),
            lambda: page.evaluate("history.back()"),
        ):
            leave()
            expect(question(page)).to_contain_text("1 unsaved change")
            button(page, "Keep editing").click()
            expect(question(page)).to_have_count(0)
            expect(name).to_have_value("Typed")
            assert "/sources" in page.url

        row(page, "The Met").click()
        button(page, "Discard").click()
        heading(page, "The Met").wait_for()
        expect(name).to_have_value("The Met")
        name.fill("Typed")
        page.get_by_role("link", name="Back to the wall").click()
        button(page, "Discard").click()
        artwork_link(page, "Sunset One").wait_for()
        assert page.url.endswith("/?q=sunset")
        page.go_forward()
        open_chicago(page)
        text(page, "Name").fill("Typed")
        page.evaluate("history.back()")
        button(page, "Discard").click()
        artwork_link(page, "Sunset One").wait_for()


def test_key_is_stored_replaced_and_removed(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The form only tells that there is one, and asks again for another server."""
    with opened_sources(browser, art_root, tmp_path) as page:
        key = text(page, "API key, if it needs one")
        button(page, "Add a source").click()
        fill_in(page, museum)
        key.fill(SECRET)
        button(page, "Save source").click()
        expect(count(page)).to_have_text("Source saved.")
        expect(key).to_have_value("")
        expect(key).to_have_attribute("placeholder", "A key is stored")
        expect(row(page, "Museum")).to_contain_text("Has a key")
        assert SECRET not in page.content()

        with open_museum() as other:
            text(page, "Search address").fill(f"{other.base}/search?q={{query}}")
            button(page, "Test source").click()
            expect(key).to_be_focused()
            expect(page.locator(".edit-problem")).to_contain_text("Enter the key again")
            assert other.requests == []
        text(page, "Search address").fill(f"{museum.base}/search?q={{query}}")
        button(page, "Remove the stored key").click()
        expect(count(page)).to_have_text("1 change, not saved yet")
        button(page, "Keep the stored key").click()
        expect(button(page, "Save source")).to_be_disabled()
        button(page, "Remove the stored key").click()
        button(page, "Save source").click()
        expect(row(page, "Museum")).to_contain_text("Works without a key")


def test_problems_stand_by_their_fields(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The first one gets the focus, and typing takes a problem away."""
    with opened_sources(browser, art_root, tmp_path) as page:
        button(page, "Add a source").click()
        fill_in(page, museum, name="The Met")
        text(page, "Title").fill("")
        text(page, "Search address").fill("museum.example/{query}")
        button(page, "Save source").click()
        address = text(page, "Search address")
        expect(address).to_be_focused()
        expect(page.locator(".edit-problem")).to_have_count(2)
        address.fill(f"{museum.base}/search?q={{query}}")
        expect(page.locator(".edit-problem")).to_have_count(1)
        text(page, "Title").fill("title")
        button(page, "Save source").click()
        expect(text(page, "Name")).to_be_focused()
        expect(page.locator(".edit-problem")).to_have_text(
            "Another source has this name."
        )
        text(page, "Words to search for").fill(" ")
        page.keyboard.press("Enter")
        expect(page.get_by_text("Enter words to search for.")).to_be_visible()


@pytest.mark.parametrize(
    "screen", [DESKTOP, TABLET, PHONE, {"width": 844, "height": 390}]
)
def test_page_fits_every_screen(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    """Side by side with room for it, and otherwise the list above the form."""
    museum.answers["/search"] = {"data": [{**BEDROOM, "title": "Long words " * 40}]}
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        cards = page.locator(".source-card")
        boxes = [cards.nth(index).bounding_box() for index in (0, 1)]
        assert boxes[0] and boxes[1]
        beside = boxes[0]["x"] + boxes[0]["width"] <= boxes[1]["x"]
        assert beside == (screen == DESKTOP)
        row(page, "The Met").click()
        expect(heading(page, "The Met")).to_be_in_viewport()
        button(page, "Add a source").click()
        expect(text(page, "Name")).to_be_in_viewport()
        fill_in(page, museum)
        button(page, "Test source").click()
        expect(report(page)).to_contain_text("Long words")
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]
        ledge = page.locator(".form-ledge").bounding_box()
        assert ledge and ledge["y"] + ledge["height"] <= screen["height"] + 1


def test_menu_shows_all_of_it_on_a_phone_on_its_side(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Nothing in it has to be scrolled to."""
    screen = {"width": 844, "height": 390}
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        page.go_back()
        wait_for_artwork(page)
        open_menu(page)
        assert menu(page).evaluate("menu => menu.scrollHeight <= menu.clientHeight")


def more(page: Page) -> Locator:
    """Return the button that shows the limits of a source."""
    return button(page, "More settings")


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_limits_are_changed_and_restored(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """They start with what the source allows. Only an own source has a header."""
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        per_minute = text(page, "Requests per minute")
        at_once = page.get_by_role("combobox", name="At the same time")
        row(page, "The Met").click()
        heading(page, "The Met").wait_for()
        expect(more(page)).to_have_attribute("aria-expanded", "false")
        expect(per_minute).to_have_count(0)
        more(page).click()
        expect(more(page)).to_have_attribute("aria-expanded", "true")
        expect(per_minute).to_have_value("4800")
        expect(at_once).to_have_value("1")
        expect_own_look(at_once)
        expect(page.get_by_text("The Met allows 80 a second.")).to_be_visible()
        expect(text(page, "Extra header, if it asks for one")).to_have_count(0)

        per_minute.fill("100")
        at_once.select_option("2")
        expect(count(page)).to_have_text("2 changes, not saved yet")
        button(page, "Save source").click()
        expect(count(page)).to_have_text("Source saved.")
        page.reload()
        heading(page, WIKIDATA).wait_for()
        row(page, "The Met").click()
        more(page).click()
        expect(per_minute).to_have_value("100")
        button(page, "Restore the defaults").click()
        expect(per_minute).to_have_value("4800")
        expect(at_once).to_have_value("1")
        per_minute.fill("0")
        button(page, "Save source").click()
        expect(per_minute).to_be_focused()
        expect(page.locator(".edit-problem")).to_have_text(
            "Enter a number from 1 to 6,000."
        )
        per_minute.fill("4800")
        button(page, "Save source").click()
        expect(count(page)).to_have_text("Source saved.")
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        button(page, "Add a source").click()
        more(page).click()
        expect(per_minute).to_have_value("60")
        expect(
            page.get_by_text("Artwall does not know this source’s limit")
        ).to_be_visible()
        header = text(page, "Extra header, if it asks for one")
        header.scroll_into_view_if_needed()
        expect(header).to_be_in_viewport()
        expect(text(page, "Its value")).to_have_attribute(
            "placeholder", "Artwall ({contact})"
        )


def test_extra_header_is_saved_and_named_as_receiving_the_contact(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        note = page.locator(".source-contact-note")
        expect(note).to_contain_text(
            "Wikidata, Art Institute of Chicago and Wikipedia receive it"
        )
        button(page, "Add a source").click()
        fill_in(page, museum)
        more(page).click()
        text(page, "Extra header, if it asks for one").fill("From")
        text(page, "Its value").fill("Artwall ({contact})")
        button(page, "Save source").click()
        expect(count(page)).to_have_text("Source saved.")
        expect(note).to_contain_text(
            "Wikidata, Art Institute of Chicago, Wikipedia and Museum receive it"
        )
        button(page, "Test source").click()
        expect(report(page)).to_contain_text("It works.")
        assert museum.requests[-1]["headers"]["from"] == (
            "Artwall (https://github.com/mhjmaas/ArtWall)"
        )


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_contact_address_is_checked_and_saved(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        contact = page.get_by_role("textbox", name="Your contact address, if you like")
        contact.fill("art lover")
        contact.press("Enter")
        expect(contact).to_have_attribute("aria-invalid", "true")
        expect(
            page.get_by_text("Enter an email address, such as you@example.org.")
        ).to_be_visible()
        contact.fill("art.lover@example.org")
        contact.press("Tab")
        expect(contact).to_have_attribute("aria-invalid", "false")
        expect(page.get_by_text("Contact address saved.")).to_be_visible()
        assert page.request.get("/api/lookup/contact").json() == {
            "address": "art.lover@example.org"
        }
        page.reload()
        expect(contact).to_have_value("art.lover@example.org")
        contact.fill("")
        contact.press("Enter")
        expect(page.get_by_text("Contact address removed.")).to_be_visible()
        assert page.request.get("/api/lookup/contact").json() == {"address": None}


def test_contact_address_typed_before_the_stored_one_arrives_stays(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(browser, art_root, tmp_path, DESKTOP) as page:
        held: list[Route] = []
        page.route("**/api/lookup/contact", held.append, times=1)
        page.reload()
        contact = page.get_by_role("textbox", name="Your contact address, if you like")
        contact.fill("art.lover@example.org")
        wait_until(page, lambda: bool(held), "the request for the stored address")
        released(page, held[0])
        expect(contact).to_have_value("art.lover@example.org")
        contact.press("Enter")
        expect(page.get_by_text("Contact address saved.")).to_be_visible()


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
def test_wikidata_is_built_in(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """First, with nothing to set up but its limits, and it cannot be removed."""
    with (
        open_wikidata() as wikidata,
        opened_sources(browser, art_root, tmp_path, screen, wikidata.base) as page,
    ):
        expect(names(page)).to_have_text(STARTING)
        expect(row(page, WIKIDATA)).to_contain_text("Built in")
        expect(
            page.get_by_text("Built in and free, so there is nothing to set up.")
        ).to_be_visible()
        expect(text(page, "Name")).to_have_count(0)
        expect(text(page, "Search address")).to_have_count(0)
        expect(button(page, "Remove")).to_have_count(0)

        button(page, "Test source").click()
        expect(report(page)).to_have_text(
            "It works. First result: The Bedroom, Vincent van Gogh, 1888."
        )
        assert wikidata.actions == ["query", "wbgetentities", "wbgetentities"]

        more(page).click()
        per_minute = text(page, "Requests per minute")
        expect(per_minute).to_have_value("200")
        expect(
            page.get_by_text(
                "Wikidata allows 200 a minute when Artwall says who it is."
            )
        ).to_be_visible()
        expect(text(page, "Extra header, if it asks for one")).to_have_count(0)
        per_minute.fill("100")
        button(page, "Save source").click()
        expect(count(page)).to_have_text("Source saved.")
        switch(page, WIKIDATA).click()
        expect(switch(page, WIKIDATA)).not_to_be_checked()
        page.reload()
        heading(page, WIKIDATA).wait_for()
        more(page).click()
        expect(per_minute).to_have_value("100")
        expect(switch(page, WIKIDATA)).not_to_be_checked()
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]


def test_wikipedia_says_what_it_is_for(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Mainly descriptions, and without limits, because it shares Wikidata's."""
    with opened_sources(browser, art_root, tmp_path) as page:
        expect(row(page, "Wikipedia")).to_contain_text("Mainly for descriptions")
        expect(switch(page, "Wikipedia")).to_be_checked()
        row(page, "Wikipedia").click()
        heading(page, "Wikipedia").wait_for()
        expect(page.get_by_text("more accurate descriptions")).to_be_visible()
        expect(button(page, "More settings")).to_have_count(0)
        expect(button(page, "Remove")).to_have_count(0)

"""Browser coverage for what matches while typing, and for the filters it leads to."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.filter_drawer import (
    drawer,
    folder,
    matches,
    named_option,
    open_library,
    open_tab,
    option_names,
    show,
)
from pages.wall import wait_for_titles
from support.described_works import filters_in_address, hang_works
from support.folder_walls import DESKTOP, PHONE, TABLET, heading_words
from support.numbered_walls import wait_for_detail
from support.waiting import next_frames, released, wait_until


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
def test_typing_lists_matches_of_every_kind(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Choosing one turns it on, and the words that found it go."""
    hang_works(tmp_path / "art")
    with open_library(browser, tmp_path, {}, screen) as page:
        search = page.get_by_role("searchbox")
        assert page.get_by_role("tab", name="Matches").count() == 0
        search.fill("MÓN")
        page.get_by_role("heading", name="Anything matching “MÓN”").wait_for()
        tab = page.get_by_role("tab", name="Matches")
        expect(tab).to_have_attribute("aria-selected", "true")
        expect(tab).to_have_text("Matches7")
        assert matches(page, "Artists") == ["Claude Monet", "Piet Mondrian"]
        assert matches(page, "Titles") == ["Saint Simon", "Monkshood"]
        assert matches(page, "Collections") == ["Monet by the sea"]
        assert matches(page, "Folders") == ["Monet and others"]
        assert matches(page, "Tags") == ["monochrome"]
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        page.get_by_role("checkbox", name="Claude Monet").check()
        expect(search).to_have_value("")
        expect(show(page)).to_have_text("Show 2 works")
        expect(tab).to_have_count(0)
        expect(named_option(page, "Artists", "Claude Monet")).to_be_checked()
        assert len(option_names(page, "Artists")) == 4

        # More words narrow the wall, and another choice widens its kind.
        search.fill("etretat")
        expect(show(page)).to_have_text("Show 1 work")
        assert matches(page, "Titles") == ["Étretat"]
        search.fill("signac")
        expect(show(page)).to_have_text("Show 0 works")
        page.get_by_role("checkbox", name="Paul Signac").check()
        expect(show(page)).to_have_text("Show 3 works")
        named_option(page, "Tags", "Sea").check()
        named_option(page, "Years", "1880s").check()
        expect(show(page)).to_have_text("Show 1 work")
        page.wait_for_url("**year=*")
        assert filters_in_address(page) == {
            "artist": ["Claude Monet", "Paul Signac"],
            "year": ["1880-1889"],
            "tag": ["Sea"],
        }
        page.reload()
        wait_for_titles(page, ["Étretat"])


def test_a_misspelled_word_finds_the_options_of_the_right_spelling(
    browser: Browser, tmp_path: Path
) -> None:
    """The drawer finds the options a misspelled word means, as the wall does."""
    works = {
        "Bal": {
            "title": "Bal du moulin",
            "artist": "Pierre-Auguste Renoir",
            "year": 1876,
            "tags": ["Renoir"],
            "collections": ["Renoir by the sea"],
        },
    }
    hang_works(tmp_path / "art", works)
    with open_library(browser, tmp_path, {}) as page:
        search = page.get_by_role("searchbox")
        for query in ("renour", "renoir"):
            search.fill(query)
            expect(page.get_by_role("tab", name="Matches")).to_be_visible()
            # The wall finds the work of the misspelled name as well.
            expect(show(page)).to_have_text("Show 1 work")
            # The drawer finds the options of the right spelling, in every kind.
            assert matches(page, "Artists") == ["Pierre-Auguste Renoir"]
            assert matches(page, "Tags") == ["Renoir"]
            assert matches(page, "Collections") == ["Renoir by the sea"]
            expect(page.get_by_role("tab", name="Artists")).to_have_text("Artists1")
            expect(page.get_by_role("tab", name="Tags")).to_have_text("Tags1")
            expect(page.get_by_role("tab", name="Collections")).to_have_text(
                "Collections1"
            )

        # A misspelled period finds it too.
        search.fill("187s")
        expect(page.get_by_role("tab", name="Matches")).to_be_visible()
        assert matches(page, "Years") == ["1870s"]

        # Choosing an option of a misspelled word works as with the right spelling.
        search.fill("renour")
        named_option(page, "Artists", "Pierre-Auguste Renoir").check()
        expect(search).to_have_value("")
        expect(show(page)).to_have_text("Show 1 work")
        page.wait_for_url("**artist=*")
        assert filters_in_address(page) == {"artist": ["Pierre-Auguste Renoir"]}


def test_a_word_that_is_spelled_right_finds_nothing_that_is_only_like_it(
    browser: Browser, tmp_path: Path
) -> None:
    """Not on the wall, and in no list, also when only a title has the word."""
    works = {
        "Lilies": {"title": "Lilies", "artist": "Auguste Renoir", "year": 1875},
        "Olympia": {"title": "Olympia", "artist": "Albert Lenoir", "year": 1885},
        "Horse": {"title": "The Horse", "artist": "Somebody", "tags": ["House"]},
    }
    hang_works(tmp_path / "art", works)
    with open_library(browser, tmp_path, {}) as page:
        search = page.get_by_role("searchbox")
        search.fill("renoir")
        expect(show(page)).to_have_text("Show 1 work")
        assert matches(page, "Artists") == ["Auguste Renoir"]

        search.fill("1870s")
        page.locator(".match-column", has_text="Years").wait_for()
        assert matches(page, "Years") == ["1870s"]

        search.fill("horse")
        page.get_by_role("link", name="The Horse", exact=True).wait_for()
        expect(page.locator(".match-column", has_text="Tags")).to_have_count(0)

        # Nothing has this one, so the titles are found by what it is like.
        search.fill("olimpia")
        page.get_by_role("link", name="Olympia", exact=True).wait_for()
        assert matches(page, "Titles") == ["Olympia"]


def test_a_misspelled_word_finds_a_folder(browser: Browser, tmp_path: Path) -> None:
    """A folder whose name is spelled like a word of the search is found too."""
    with open_library(browser, tmp_path, {"Renoir works": 1}) as page:
        search = page.get_by_role("searchbox")
        for query in ("renour", "renoir"):
            search.fill(query)
            expect(page.get_by_role("tab", name="Matches")).to_be_visible()
            assert matches(page, "Folders") == ["Renoir works"]
            expect(show(page)).to_have_text("Show 1 work")
        open_tab(page, "Folders")
        assert option_names(page, "Folders") == ["Renoir works"]


def test_lists_are_limited_and_show_all(browser: Browser, tmp_path: Path) -> None:
    """The largest come first, and a list goes on in its own tab."""
    works = {
        f"Work {number}": {"title": f"Boat {number}", "artist": f"Artist {number % 12}"}
        for number in range(30)
    }
    hang_works(tmp_path / "art", works)
    with open_library(browser, tmp_path, {}) as page:
        search = page.get_by_role("searchbox")
        search.fill("artist")
        page.get_by_role("button", name="Show all 12 artists").wait_for()
        assert matches(page, "Artists") == [f"Artist {number}" for number in range(7)]
        page.get_by_role("button", name="Show all 12 artists").click()
        expect(page.get_by_role("tab", name="Artists")).to_have_attribute(
            "aria-selected", "true"
        )
        search.fill("artist 1")
        # The tab that was opened stays, until the words are gone.
        assert option_names(page, "Artists") == ["Artist 1", "Artist 10", "Artist 11"]
        search.fill("")
        search.fill("boat")
        expect(page.locator(".match-heading")).to_have_text(["Titles30"])
        assert len(matches(page, "Titles")) == 7
        search.fill("no such thing")
        page.get_by_text("Nothing is called “no such thing”").wait_for()


def test_matches_work_from_the_keyboard(browser: Browser, tmp_path: Path) -> None:
    """Arrows go through the columns, and a choice goes back to the field."""
    hang_works(tmp_path / "art")
    with open_library(browser, tmp_path, {}) as page:
        search = page.get_by_role("searchbox")
        search.fill("mon")
        page.locator(".match-column", has_text="Titles").wait_for()

        def focused() -> str:
            name: str = page.evaluate(
                "document.activeElement.ariaLabel ?? document.activeElement.title"
            )
            return name

        page.keyboard.press("ArrowDown")
        assert focused() == "Claude Monet"
        page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowRight")
        assert focused() == "Monkshood"
        page.keyboard.press("ArrowRight")
        assert focused() == "Monet by the sea"
        page.keyboard.press("End")
        assert focused() == "monochrome"
        page.keyboard.press("ArrowRight")
        assert focused() == "monochrome"
        page.keyboard.press("Home")
        page.keyboard.press("Space")
        expect(search).to_be_focused()
        expect(search).to_have_value("")
        page.keyboard.press("ArrowDown")
        assert focused() == "Claude Monet"


def test_a_found_folder_shows_where_it_is(browser: Browser, tmp_path: Path) -> None:
    """The folders open around the one that was chosen."""
    folders = {"Style/Cubism": 1, "Style/Etching": 2, "Top 10": 1}
    with open_library(browser, tmp_path, folders) as page:
        page.get_by_role("searchbox").fill("etch")
        page.get_by_role("checkbox", name="Etching").check()
        expect(page.get_by_role("tab", name="Folders")).to_have_attribute(
            "aria-selected", "true"
        )
        assert option_names(page, "Folders in Style") == ["Cubism", "Etching"]
        expect(folder(page, "Style/Etching")).to_be_checked()
        page.keyboard.press("ArrowDown")
        assert heading_words(page)[0][:2] == ["Etching", "Style"]


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_a_title_opens_its_artwork(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """It hangs in its place among the matches, and Back returns to them."""
    works = {f"Work {number:03}": {"artist": "Anna"} for number in range(200)}
    works["Work 150"] = {"title": "Étretat by Anna", "artist": "Anna"}
    hang_works(tmp_path / "art", works)
    with open_library(browser, tmp_path, {}, screen, "/?artist=anna") as page:
        entries = page.evaluate("history.length")
        page.get_by_role("searchbox").fill("anna")
        drawer(page).get_by_role("link", name="Étretat by Anna").click()
        wait_for_detail(page, "Étretat by Anna")
        expect(page.locator(".detail-position")).to_have_text("151 of 200")
        assert page.evaluate("history.length") == entries + 1
        page.get_by_role("button", name="Next artwork").click()
        wait_for_detail(page, "Work 151")
        page.go_back()
        page.locator("#wall [data-artwork-id]").first.wait_for()
        assert drawer(page).count() == 0
        expect(page.get_by_role("searchbox")).to_have_value("anna")
        assert filters_in_address(page) == {"artist": ["anna"], "q": ["anna"]}


def test_older_titles_never_replace_newer_ones(
    browser: Browser, tmp_path: Path
) -> None:
    """An answer that arrives late is for words that are gone."""
    hang_works(tmp_path / "art")
    with open_library(browser, tmp_path, {}) as page:
        held: list[Route] = []
        page.route("**/api/art/titles?*title=mon&*", held.append)
        search = page.get_by_role("searchbox")
        search.fill("mon")
        page.locator(".match-column", has_text="Artists").wait_for()
        wait_until(page, lambda: bool(held), "the search for mon")
        next_frames(page)
        assert len(held) == 1
        search.fill("monk")
        page.get_by_role("link", name="Monkshood", exact=True).wait_for()
        for route in held:
            released(page, route)
        assert matches(page, "Titles") == ["Monkshood"]

        page.route("**/api/art/titles?*title=harbor*", lambda route: route.abort())
        search.fill("harbor")
        page.get_by_role("alert").get_by_text("could not be loaded").wait_for()
        assert matches(page, "Titles") == []
        page.unroute("**/api/art/titles?*title=harbor*")
        page.get_by_role("button", name="Try again").click()
        page.get_by_role("link", name="Harbor", exact=True).wait_for()
        search.fill("1880")
        page.locator(".match-column", has_text="Years").wait_for()
        assert matches(page, "Years") == ["1880s"]

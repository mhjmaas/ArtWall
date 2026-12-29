"""Browser coverage for the filters and groups that are codes, whose words the page
has: beside names that are the same words, and in another language."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, expect

from pages.filter_drawer import (
    collection,
    favorites,
    matches,
    named_option,
    open_filters,
    open_library,
    open_tab,
    option_names,
    show,
)
from pages.language import speak
from pages.wall import artwork_link, wait_for_titles
from support.described_works import filters_in_address, hang_works
from support.folder_walls import heading_words, wait_for_a_heading

LIKE_LABELS: dict[str, dict[str, Any]] = {
    "One": {"title": "Nobody", "tags": ["Favorites"], "collections": ["Favorites"]},
    "Two": {"title": "Somebody", "artist": "Artist unknown", "tags": ["Sea"]},
}
OF_ALL_TIMES: dict[str, dict[str, Any]] = {
    "One": {"title": "Oud", "year": 1580, "artist": "Anna Ode"},
    "Two": {"title": "Eeuw", "year": 1650},
    "Three": {"title": "Half", "year": 1820},
    "Four": {"title": "Jaren", "year": 1885},
    "Five": {"title": "Nieuw", "year": 1990},
    "Six": {"title": "Zonder"},
}


def test_a_name_with_the_words_of_a_label_is_another_filter(
    browser: Browser, tmp_path: Path
) -> None:
    hang_works(tmp_path / "art", LIKE_LABELS)
    with open_library(browser, tmp_path, {}) as page:
        artwork_link(page, "Somebody").click()
        page.get_by_role("button", name="Artist unknown", exact=True).click()
        wait_for_titles(page, ["Somebody"])
        assert heading_words(page) == [["Artist unknown", "1 work"]]
        assert filters_in_address(page) == {"artist": ["~~Artist unknown"]}

        page.goto("/?artist=~none")
        wait_for_titles(page, ["Nobody"])
        assert heading_words(page) == [["Artist unknown", "1 work"]]
        open_filters(page)
        open_tab(page, "Artists")
        assert option_names(page, "Artists") == ["Artist unknown"] * 2
        ticked = page.get_by_role("checkbox", name="Artist unknown", checked=True)
        expect(ticked).to_have_count(1)

        page.goto("/")
        open_filters(page)
        expect(favorites(page)).to_be_visible()
        collection(page, "Favorites").check()
        expect(show(page)).to_have_text("Show 1 work")
        expect(favorites(page)).not_to_be_checked()


def test_an_old_address_marks_the_filter_that_it_stands_for(
    browser: Browser, tmp_path: Path
) -> None:
    """Taking it off leaves nothing of it behind."""
    hang_works(tmp_path / "art", OF_ALL_TIMES)
    old = "/?year=Before 1600&year=1880s&year=1950 and later&year=1820s"
    with open_library(browser, tmp_path, {}, path=old) as page:
        wait_for_titles(page, ["Oud", "Jaren", "Nieuw"])
        open_filters(page)
        named_option(page, "Years", "1880s").uncheck()
        wait_for_titles(page, ["Oud", "Nieuw"])
        page.wait_for_url("**/?year=before-1600&year=from-1950")

        page.goto("/?artist=artist UNKNOWN&artist=Anna Ode")
        artwork_link(page, "Zonder").wait_for()
        open_filters(page)
        named_option(page, "Artists", "Artist unknown").uncheck()
        wait_for_titles(page, ["Oud"])
        page.wait_for_url("**/?artist=Anna+Ode")


def test_every_label_has_words_in_another_language(
    browser: Browser, tmp_path: Path
) -> None:
    """The search field finds them by the words on the screen, and the wall names its
    groups with them."""
    hang_works(tmp_path / "art", OF_ALL_TIMES)
    with open_library(browser, tmp_path, {}) as page:
        speak(page, "nl")
        page.reload()
        page.get_by_role("button", name="Filters").click()
        open_tab(page, "Jaren")
        assert option_names(page, "Jaren") == [
            "Vóór 1600",
            "1600–1699",
            "1800–1849",
            "Jaren 1880",
            "1950 en later",
            "Jaar onbekend",
        ]
        search = page.get_by_role("searchbox")
        search.fill("onbekend")
        expect(page.get_by_role("checkbox", name="Kunstenaar onbekend")).to_be_visible()
        assert matches(page, "Kunstenaars") == ["Kunstenaar onbekend"]
        assert matches(page, "Jaren") == ["Jaar onbekend"]
        search.fill("unknown")
        expect(page.get_by_text("Niets heet “unknown”")).to_be_visible()

        page.goto("/?artist=~none&artist=Anna Ode&style=~none")
        wait_for_a_heading(page)
        assert [words[0] for words in heading_words(page)] == [
            "Anna Ode",
            "Kunstenaar onbekend",
        ]
        work = page.get_by_role("link", name="Zonder, kunstenaar onbekend", exact=True)
        expect(work).to_be_visible()

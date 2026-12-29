"""Browser coverage for what artist, year, and tag filters do beyond the drawer."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.filter_drawer import (
    collection,
    open_filters,
    open_library,
    open_tab,
    option_names,
    show,
)
from pages.wall import artwork_link, wait_for_titles
from support.described_works import filters_in_address, hang_works
from support.folder_walls import heading_words, wait_for_a_heading


def test_headings_and_saved_searches_know_every_kind(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall says what hangs there, and it can all be kept as a collection."""
    hang_works(tmp_path / "art")
    address = (
        "/?tag=Sea&artist=Claude Monet&artist=Paul Signac&year=1890-1899&year=1880-1889"
    )
    with open_library(browser, tmp_path, {}, path=address) as page:
        others = "tagged Sea, from the 1880s or the 1890s"
        assert heading_words(page) == [
            ["Claude Monet", others, "1 work"],
            ["Paul Signac", others, "1 work"],
        ]
        open_filters(page)
        page.get_by_role("button", name="Save as collection").click()
        page.get_by_label("Collection name").fill("Coast")
        page.keyboard.press("Enter")
        expect(collection(page, "Coast", saved=True)).to_be_visible()
        page.get_by_role("button", name="Clear", exact=True).click()
        expect(show(page)).to_have_text("Show 5 works")
        collection(page, "Coast", saved=True).check()
        expect(show(page)).to_have_text("Show 2 works")

        for query, words in {
            "year=1880-1889": ["1880s", "1 work"],
            # As an old address has it.
            "artist=Artist unknown&year=Before 1600": [
                "Artist unknown",
                "from before 1600",
                "1 work",
            ],
            "folder=Monet and others&artist=~none&artist=Piet Mondrian"
            "&year=no-year&tag=monochrome": [
                "Piet Mondrian",
                "in Monet and others, tagged monochrome, from an unknown year",
                "1 work",
            ],
        }.items():
            page.goto(f"/?{query}")
            wait_for_a_heading(page)
            assert heading_words(page) == [words]


def test_the_label_leads_to_the_artist_and_the_tags(
    browser: Browser, tmp_path: Path
) -> None:
    """Both lead to the wall with only that filter."""
    hang_works(tmp_path / "art")
    with open_library(browser, tmp_path, {}, path="/?q=etretat") as page:
        artwork_link(page, "Étretat").click()
        page.get_by_role("button", name="Sea", exact=True).click()
        wait_for_titles(page, ["Étretat", "Harbor"])
        assert filters_in_address(page) == {"tag": ["Sea"]}
        page.go_back()
        page.get_by_role("button", name="Claude Monet", exact=True).click()
        wait_for_titles(page, ["Étretat", "Monkshood"])
        assert filters_in_address(page) == {"artist": ["Claude Monet"]}


def test_a_question_closes_with_the_filters_it_is_about(
    browser: Browser, tmp_path: Path
) -> None:
    """Without anything to save there is no reason to give."""
    hang_works(tmp_path / "art")
    with open_library(browser, tmp_path, {}) as page:
        search = page.get_by_role("searchbox")
        search.fill("monet")
        page.get_by_role("button", name="Save as collection").click()
        page.get_by_label("Collection name").wait_for()
        search.fill("")
        expect(page.get_by_label("Collection name")).to_have_count(0)
        expect(search).to_be_focused()
        assert page.get_by_text("to save").count() == 0
        open_tab(page, "Years")
        assert option_names(page, "Years") == [
            "Before 1600",
            "1870s",
            "1880s",
            "1890s",
            "Year unknown",
        ]

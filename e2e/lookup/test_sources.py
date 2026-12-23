"""Browser coverage for the metadata sources in Settings: the overview of all of them,
and what each kind of source has to set."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.edit_form import button
from pages.setup import part_button, title, title_line, way_up
from pages.sources import (
    ADD,
    CHICAGO,
    LIMITS,
    OVERVIEW,
    READING,
    REMOVE,
    RIJKSMUSEUM,
    STARTING,
    WIKIDATA,
    entry,
    fold,
    names,
    open_source,
    opened_sources,
    report,
    row,
    switch,
)
from support.fake_wikidata import open_wikidata
from support.folder_walls import DESKTOP, PHONE, SMALL_PHONE, TABLET


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, SMALL_PHONE])
def test_sources_stand_by_when_they_are_asked(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """What cannot work yet has no switch, and leads to what there is to do."""
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        expect(title(page)).to_have_text(OVERVIEW)
        expect(names(page)).to_have_text([*STARTING, ADD])
        expect(names(page, "When those have no match")).to_have_text(
            ["WikiArt", "Web search"]
        )
        expect(names(page, "For descriptions")).to_have_text(["Wikipedia"])
        expect(names(page, "Who is asking")).to_have_text(["Your contact address"])
        for name, line in {
            WIKIDATA: "Art from museums all over the world",
            CHICAGO: "Its own collection, with descriptions",
            "The Met": "Its own collection",
            "WikiArt": "Well-known artists, with styles",
            "Web search": "For works that no source has",
            "Wikipedia": "What it says about well-known works",
            "Your contact address": "Not given",
        }.items():
            expect(entry(page, name).locator("small")).to_have_text(line)
        expect(page.get_by_role("switch")).to_have_count(6)
        for name in ("WikiArt", "Web search"):
            expect(entry(page, name)).to_contain_text("Set up")
            expect(entry(page, name).get_by_role("switch")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        row(page, "WikiArt").click()
        expect(title(page)).to_have_text("WikiArt")
        expect(page.get_by_role("switch")).to_have_count(0)


def test_all_of_an_entry_opens_it_but_its_switch(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The switch saves at once, and the menu counts along."""
    with opened_sources(browser, art_root, tmp_path) as page:
        expect(part_button(page, "Metadata sources")).to_contain_text("6 in use")
        switch(page, "The Met").click()
        expect(switch(page, "The Met")).not_to_be_checked()
        expect(title(page)).to_have_text(OVERVIEW)
        expect(part_button(page, "Metadata sources")).to_contain_text("5 in use")

        place = entry(page, "The Met").bounding_box()
        assert place
        # On the chevron, at the far end.
        page.mouse.click(place["x"] + place["width"] - 6, place["y"] + 20)
        expect(title(page)).to_have_text("The Met")
        expect(title_line(page)).to_contain_text("Off")
        switch(page, "The Met").press("Space")
        expect(switch(page, "The Met")).to_be_checked()
        expect(title_line(page)).to_contain_text("On")

        page.route("**/enabled", lambda route: route.abort())
        switch(page, "The Met").click()
        expect(page.get_by_role("alert")).to_contain_text("could not be switched")
        way_up(page, "All sources").click()
        switch(page, WIKIDATA).click()
        expect(page.get_by_role("alert")).to_contain_text("Wikidata could not be")
        expect(switch(page, WIKIDATA)).to_be_checked()


def test_sources_that_cannot_be_loaded_can_be_tried_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Web search is loaded by itself, and says so by itself."""
    with opened_sources(browser, art_root, tmp_path) as page:
        page.route("**/api/sources", lambda route: route.abort())
        page.route("**/api/web-search", lambda route: route.abort())
        page.reload()
        expect(page.get_by_role("alert")).to_contain_text(
            "The sources could not be loaded."
        )
        page.unroute("**/api/sources")
        button(page, "Try again").click()
        expect(names(page)).to_have_text([*STARTING, ADD])
        expect(page.get_by_role("alert")).to_contain_text(
            "Web search could not be loaded."
        )
        expect(names(page, "When those have no match")).to_have_text(["WikiArt"])


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
def test_wikidata_is_built_in(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """There is nothing to set up but its limits, and it cannot be removed."""
    with (
        open_wikidata() as wikidata,
        opened_sources(browser, art_root, tmp_path, screen, wikidata.base) as page,
    ):
        open_source(page, WIKIDATA)
        expect(
            page.get_by_text("Built in and free, so there is nothing to set up.")
        ).to_be_visible()
        expect(fold(page, READING)).to_have_count(0)
        expect(fold(page, LIMITS)).to_be_visible()
        expect(button(page, REMOVE)).to_have_count(0)

        button(page, "Test source").click()
        expect(report(page)).to_have_text(
            "It works. First result: The Bedroom, Vincent van Gogh, 1888."
        )
        assert wikidata.actions == ["query", "wbgetentities", "wbgetentities"]


def test_wikipedia_and_the_museums_say_what_they_are_for(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Wikipedia has no limits, because it shares Wikidata's."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_source(page, "Wikipedia")
        expect(page.get_by_text("more accurate descriptions")).to_be_visible()
        for name in (LIMITS, READING, REMOVE):
            expect(button(page, name)).to_have_count(0)
        way_up(page, "All sources").click()
        open_source(page, RIJKSMUSEUM)
        expect(page.get_by_text("title and description in Dutch")).to_be_visible()
        way_up(page, "All sources").click()
        open_source(page, CHICAGO)
        expect(page.get_by_text("years, descriptions and pictures")).to_be_visible()
        way_up(page, "All sources").click()
        open_source(page, "The Met")
        expect(page.get_by_text("years and pictures from")).to_be_visible()

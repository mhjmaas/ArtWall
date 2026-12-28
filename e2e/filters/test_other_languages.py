"""Finding art in the filter drawer by what it is called in another language."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from artwall.core.addresses import to_address
from pages.filter_drawer import (
    matched_names,
    open_library,
    open_tab,
    option_names,
)
from pages.language import speak
from pages.wall import wait_for_titles
from support.described_works import filters_in_address, hang_works
from support.folder_walls import DESKTOP, PHONE
from support.waiting import wait_until

# The tag harbour is one of the starter lists, which have it in Dutch too: haven.
WORKS: dict[str, dict[str, Any]] = {
    "Boats": {"title": "Boats", "tags": ["harbour"], "language": "en"},
    "Fog": {"title": "Haven of fog", "tags": ["havens"], "language": "en"},
    "Watch": {
        "title": "The Night Watch",
        "artist": "Rembrandt",
        "tags": ["harbour"],
        "language": "en",
    },
}
IN_DUTCH = {"The Night Watch": "De Nachtwacht", "Boats": "Boten in de haven"}

Rows = list[tuple[str, str | None]]


@contextmanager
def gallery(
    browser: Browser, tmp_path: Path, screen: dict[str, int] = DESKTOP
) -> Iterator[Page]:
    """Open a wall in English with works of which two have a Dutch title too."""
    hang_works(tmp_path / "art", WORKS)
    with open_library(browser, tmp_path, {}, screen) as page:
        for work in page.request.get("/api/art").json()["items"]:
            if title := IN_DUTCH.get(work["title"]):
                saved = page.request.patch(
                    f"/api/art/{to_address(work['id'])}",
                    data={"title": title, "language": "nl"},
                )
                assert saved.ok, saved.text()
        yield page


def expect_rows(page: Page, kind: str, expected: Rows) -> None:
    """Wait until these are the matches of a kind."""
    wait_until(
        page, lambda: matched_names(page, kind) == expected, f"{kind}: {expected}"
    )


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["computer", "phone"])
def test_words_of_either_language_find_a_work_before_and_after_a_switch(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """The title that has the words stands below the one on the screen, when that one
    does not have them."""
    english, dutch = "The Night Watch", "De Nachtwacht"
    with gallery(browser, tmp_path, screen) as page:
        search = page.get_by_role("searchbox")
        for language, column, shown, other in (
            ("en", "Titles", english, dutch),
            ("nl", "Titels", dutch, english),
        ):
            speak(page, language)
            for words, has_them in (
                ("Night Watch", english),
                ("Nachtwacht", dutch),
                ("Rembrandt nachtwacht", dutch),
            ):
                search.fill(words)
                below = None if has_them == shown else other
                expect_rows(page, column, [(shown, below)])
                wait_for_titles(page, [shown])


def test_matches_with_the_words_on_the_screen_come_first(
    browser: Browser, tmp_path: Path
) -> None:
    """Also before those with more works. The page follows a switch meanwhile."""
    with gallery(browser, tmp_path) as page:
        page.get_by_role("searchbox").fill("haven")
        expect_rows(page, "Tags", [("havens", None), ("harbour", "haven")])
        expect_rows(
            page, "Titles", [("Haven of fog", None), ("Boats", "Boten in de haven")]
        )
        page.get_by_role("tab", name="Tags").click()
        assert option_names(page, "Tags") == ["havens", "harbour"]

        speak(page, "nl")
        page.get_by_role("tab", name="Gevonden").click()
        expect_rows(page, "Tags", [("haven", None), ("havens", None)])
        expect_rows(
            page, "Titels", [("Boten in de haven", None), ("Haven of fog", None)]
        )


def test_a_screen_reader_hears_the_other_name(browser: Browser, tmp_path: Path) -> None:
    with gallery(browser, tmp_path) as page:
        speak(page, "nl")
        page.get_by_role("searchbox").fill("harbour")
        harbour = page.get_by_role("checkbox", name="haven", exact=True)
        expect(harbour).to_have_accessible_description(re.compile("^harbour 2 "))
        below = page.get_by_text("harbour", exact=True)
        expect(below).to_have_attribute("lang", "en")

        page.get_by_role("searchbox").fill("night")
        link = page.get_by_role("link", name="De Nachtwacht The Night Watch")
        expect(link).to_be_visible()

        # Once it is chosen, only the name on the screen is left.
        page.get_by_role("searchbox").fill("harbour")
        harbour.check()
        expect(page.get_by_role("searchbox")).to_have_value("")
        open_tab(page, "Tags")
        expect(harbour).to_have_accessible_description(re.compile("^2 "))


def test_an_address_with_words_finds_the_same_works_after_a_switch(
    browser: Browser, tmp_path: Path
) -> None:
    with gallery(browser, tmp_path) as page:
        page.goto("/?q=night+watch", wait_until="domcontentloaded")
        wait_for_titles(page, ["The Night Watch"])
        speak(page, "nl")
        wait_for_titles(page, ["De Nachtwacht"])
        assert filters_in_address(page) == {"q": ["night watch"]}
        page.reload()
        wait_for_titles(page, ["De Nachtwacht"])

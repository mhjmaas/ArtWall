"""Browser coverage for filtering by style, by kind, and by curation status."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.filter_drawer import (
    collection,
    drawer,
    matches,
    named_option,
    open_filters,
    open_tab,
    option_names,
    show,
)
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from support.described_works import filters_in_address, hang_works
from support.folder_walls import DESKTOP, PHONE, TABLET, heading_words
from support.numbered_walls import wait_for_detail
from support.server import running_server

TABS = [
    "Collections",
    "Folders",
    "Artists",
    "Styles",
    "Years",
    "Tags",
    "Kind and status",
]
# What each title is given, after its folder is marked as art.
DETAILS: dict[str, dict[str, Any]] = {
    "Étretat": {"style": "Impressionism"},
    "Monkshood": {"style": "Impressionism"},
    "Harbor": {"style": "Neo-Impressionism"},
    "Squares": {"kind": "ai-image"},
}


def describe(page: Page, title: str, changes: dict[str, Any]) -> None:
    """Save details of the artwork with this title, as the edit form does."""
    [artwork] = page.request.get("/api/art", params={"title": title}).json()["items"]
    saved = page.request.patch(f"/api/art/{artwork['id']}", data=changes)
    assert saved.ok, saved.text()


@contextmanager
def curated_library(
    browser: Browser, tmp_path: Path, screen: dict[str, int] = DESKTOP, path: str = "/"
) -> Iterator[Page]:
    """Open a wall of art whose works have styles, kinds, and statuses."""
    hang_works(tmp_path / "art")
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        page.request.post("/api/rescan")
        mark = {"folder": "Monet and others", "kind": "art"}
        assert page.request.put("/api/folders/mark", data=mark).ok
        for title, changes in DETAILS.items():
            describe(page, title, changes)
        page.goto(path, wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def tab_names(page: Page) -> list[str]:
    names: list[str] = (
        page.get_by_role("tablist", name="Kind of filter")
        .get_by_role("tab")
        .evaluate_all("(tabs) => tabs.map((tab) => tab.firstChild.textContent)")
    )
    return names


def test_styles_have_a_tab_of_their_own(browser: Browser, tmp_path: Path) -> None:
    """Only styles with works are there, with those without one as one more."""
    with curated_library(browser, tmp_path) as page:
        open_filters(page)
        assert tab_names(page) == TABS
        open_tab(page, "Styles")
        expect(page.get_by_role("heading", name="Styles")).to_be_visible()
        assert option_names(page, "Styles") == [
            "Impressionism",
            "No style yet",
            "Neo-Impressionism",
        ]
        page.get_by_role("button", name="Most works first").click()
        assert option_names(page, "Styles") == [
            "Impressionism",
            "Neo-Impressionism",
            "No style yet",
        ]

        named_option(page, "Styles", "Impressionism").check()
        expect(show(page)).to_have_text("Show 2 works")
        named_option(page, "Tags", "Sea").check()
        expect(show(page)).to_have_text("Show 1 work")
        page.wait_for_url("**tag=*")
        assert filters_in_address(page) == {"style": ["Impressionism"], "tag": ["Sea"]}
        page.reload()
        wait_for_titles(page, ["Étretat"])

        # An old address, from before the works without a style had a code.
        page.goto("/?style=no+STYLE+yet")
        wait_for_titles(page, ["Saint Simon", "Squares"])


def test_typing_finds_styles_but_leaves_kinds_and_statuses_whole(
    browser: Browser, tmp_path: Path
) -> None:
    with curated_library(browser, tmp_path) as page:
        page.get_by_role("searchbox").fill("impression")
        page.get_by_role("heading", name="Anything matching “impression”").wait_for()
        assert matches(page, "Styles") == ["Impressionism", "Neo-Impressionism"]
        page.get_by_role("tab", name="Styles").click()
        assert option_names(page, "Styles") == ["Impressionism", "Neo-Impressionism"]
        page.get_by_role("tab", name="Kind and status").click()
        assert option_names(page, "Kind") == ["Art", "AI images", "Other"]
        page.get_by_role("checkbox", name="Not curated").check()
        expect(show(page)).to_have_text("Show 1 work")


def counted_options(page: Page, list_name: str) -> list[str]:
    """Return the options of a list with their counts, as in "Art 4"."""
    texts: list[str] = (
        page.get_by_role("list", name=list_name)
        .get_by_role("listitem")
        .evaluate_all(
            "(items) => items.map((item) => item.innerText.split('\\n').join(' '))"
        )
    )
    return texts


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
def test_every_kind_and_status_is_there_to_choose(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Each counts the works with exactly that value, also none."""
    with curated_library(browser, tmp_path, screen) as page:
        open_filters(page)
        open_tab(page, "Kind and status")
        tab = page.get_by_role("tab", name="Kind and status")
        expect(tab).to_have_text("Kind and status9")
        expect(tab).to_be_in_viewport()
        assert counted_options(page, "Kind") == ["Art 4", "AI images 1", "Other 0"]
        assert counted_options(page, "Curation") == [
            "Curated 0",
            "Match not confirmed 0",
            "Unable to match 0",
            "Checked by you 4",
            "Waiting 0",
            "Not curated 1",
        ]
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        page.get_by_role("checkbox", name="Art", exact=True).check()
        page.get_by_role("checkbox", name="Checked by you").check()
        expect(show(page)).to_have_text("Show 3 works")
        page.get_by_role("checkbox", name="Not curated").check()
        expect(show(page)).to_have_text("Show 4 works")
        page.wait_for_url("**status=not-curated*")
        assert filters_in_address(page) == {
            "kind": ["art"],
            "status": ["checked-by-you", "not-curated"],
        }
        page.reload()
        wait_for_titles(page, ["Étretat", "Harbor", "Saint Simon", "Monkshood"])
        assert heading_words(page) == [
            [
                "Monet and others",
                "checked by you or not curated, only art",
                "4 works",
            ]
        ]
        if screen != PHONE:
            remove = page.get_by_role("button", name="Remove filter Art")
            remove.click()
            wait_for_titles(
                page, ["Étretat", "Harbor", "Saint Simon", "Monkshood", "Squares"]
            )


def test_the_style_on_a_label_leads_to_the_wall_of_that_style(
    browser: Browser, tmp_path: Path
) -> None:
    with curated_library(browser, tmp_path) as page:
        artwork_link(page, "Harbor").click()
        wait_for_detail(page, "Harbor")
        page.get_by_role("button", name="Neo-Impressionism", exact=True).click()
        wait_for_titles(page, ["Harbor"])
        assert filters_in_address(page) == {"style": ["Neo-Impressionism"]}


def test_saved_searches_keep_styles_kinds_and_statuses(
    browser: Browser, tmp_path: Path
) -> None:
    address = "/?style=Impressionism&kind=art&status=checked-by-you"
    with curated_library(browser, tmp_path, path=address) as page:
        open_filters(page)
        page.get_by_role("button", name="Save as collection").click()
        page.get_by_label("Collection name").fill("Checked impressions")
        page.keyboard.press("Enter")
        expect(collection(page, "Checked impressions", saved=True)).to_be_visible()
        page.get_by_role("button", name="Clear", exact=True).click()
        expect(show(page)).to_have_text("Show 5 works")
        collection(page, "Checked impressions", saved=True).check()
        expect(show(page)).to_have_text("Show 2 works")


def test_every_tab_fits_the_drawer_at_its_lowest(
    browser: Browser, tmp_path: Path
) -> None:
    """With words, Matches comes first, and still no tab scrolls out of sight."""
    with curated_library(browser, tmp_path, {"width": 1024, "height": 640}) as page:
        page.get_by_role("searchbox").fill("impression")
        tabs = page.get_by_role("tablist", name="Kind of filter")
        expect(tabs.get_by_role("tab")).to_have_count(len(TABS) + 1)
        assert drawer(page).bounding_box()["height"] == 330  # type: ignore[index]
        rail = page.locator(".drawer-rail").bounding_box()
        last = tabs.get_by_role("tab").last.bounding_box()
        assert rail is not None and last is not None
        assert last["y"] + last["height"] <= rail["y"] + rail["height"]
        assert last["height"] >= 36

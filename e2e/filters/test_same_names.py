"""Two entries with one name in the filters, on the wall, and on a label: a user's own tag
“haven” beside the starter tag “harbour”, which is called so in Dutch."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from artwall.core.addresses import to_address
from pages.detail import wait_for_details
from pages.filter_drawer import count_of, line_below, open_library
from pages.language import speak
from pages.wall import wait_for_titles
from support.described_works import hang_works
from support.folder_walls import DESKTOP, PHONE
from support.waiting import wait_until

WORKS: dict[str, dict[str, Any]] = {
    "Boats": {"title": "Boats", "tags": ["harbour"]},
    "Ropes": {"title": "Ropes", "tags": ["harbour"]},
    "Own": {"title": "Our quay"},
    "Zoom": {"title": "Buoy", "tags": ["~5"]},
    "Numbered": {"title": "Pier", "tags": ["pier~12"]},
}


@contextmanager
def gallery(
    browser: Browser, tmp_path: Path, screen: dict[str, int] = DESKTOP
) -> Iterator[Page]:
    """Open the wall in Dutch."""
    hang_works(tmp_path / "art", WORKS)
    with open_library(browser, tmp_path, {}, screen) as page:
        request = page.request
        assert request.post("/api/lists/tags", data={"name": "haven"}).ok
        [own] = [
            one
            for one in request.get("/api/art").json()["items"]
            if one["title"] == "Our quay"
        ]
        address = f"/api/art/{to_address(own['id'])}"
        assert request.patch(address, data={"tags": ["haven"]}).ok
        speak(page, "nl")
        yield page


def open_tags(page: Page) -> Locator:
    """Open the drawer at the tags, and return those that are called haven."""
    page.get_by_role("button", name="Filters").first.click()
    page.get_by_role("tab", name="Tags").click()
    return (
        page.get_by_role("list", name="Tags")
        .get_by_role("listitem")
        .filter(has=page.get_by_role("checkbox", name="haven", exact=True))
    )


def tags_in_address(page: Page) -> list[str]:
    return parse_qs(urlsplit(page.url).query).get("tag", [])


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["computer", "phone"])
def test_each_of_two_tags_filters_by_itself(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    with gallery(browser, tmp_path, screen) as page:
        both = open_tags(page)
        expect(both).to_have_count(2)
        # What tells them apart, and how many works each has.
        starter = both.filter(has_text="harbour")
        own = both.filter(has_not_text="harbour")
        expect(line_below(starter)).to_have_attribute("lang", "en")
        expect(count_of(starter)).to_have_text("2")
        expect(count_of(own)).to_have_text("1")

        options = page.request.get("/api/art/options").json()["tags"]
        values = {
            one["count"]: one["value"] for one in options if one["name"] == "haven"
        }
        for row, other, titles in (
            (own, starter, ["Our quay"]),
            (starter, own, ["Boats", "Ropes"]),
        ):
            row.get_by_role("checkbox").check()
            expect(other.get_by_role("checkbox")).not_to_be_checked()
            page.get_by_role("button", name=re.compile("^Toon ")).click()
            wait_for_titles(page, titles)
            value = values[len(titles)]
            assert re.fullmatch(r"haven~\d+", value)
            wait_until(
                page, lambda now=value: tags_in_address(page) == [now], "its address"
            )

            page.reload()
            wait_for_titles(page, titles)
            if screen == DESKTOP:
                token = page.get_by_role("button", name="Filter haven weghalen")
                expect(token).to_have_text("haven")
            open_tags(page)
            expect(row.get_by_role("checkbox")).to_be_checked()
            expect(other.get_by_role("checkbox")).not_to_be_checked()

            speak(page, "en")
            wait_for_titles(page, titles)
            speak(page, "nl")
            wait_for_titles(page, titles)
            wait_until(
                page, lambda now=value: tags_in_address(page) == [now], "its address"
            )
            row.get_by_role("checkbox").uncheck()
            wait_for_titles(page, ["Boats", "Pier", "Our quay", "Ropes", "Buoy"])


def test_one_line_tells_what_matches_and_which_one_it_is(
    browser: Browser, tmp_path: Path
) -> None:
    with gallery(browser, tmp_path) as page:
        both = open_tags(page)
        for words, count in (("haven", 2), ("harbour", 1)):
            page.get_by_role("searchbox").fill(words)
            page.get_by_role("tab", name="Tags").click()
            expect(both).to_have_count(count)
            lines = line_below(both)
            expect(lines).to_have_text(["harbour"])


def test_a_label_opens_the_wall_of_its_own_tag(
    browser: Browser, tmp_path: Path
) -> None:
    with gallery(browser, tmp_path) as page:
        for title, titles in (
            ("Our quay", ["Our quay"]),
            ("Boats", ["Boats", "Ropes"]),
        ):
            page.goto("/", wait_until="domcontentloaded")
            page.get_by_role("link", name=title).first.click()
            tags = page.get_by_role("list", name="Tags")
            wait_for_details(page)
            tags.get_by_role("button", name="haven", exact=True).click()
            wait_for_titles(page, titles)


@pytest.mark.parametrize(
    ("name", "title"), [("pier~12", "Pier"), ("~5", "Buoy")], ids=["number", "only"]
)
def test_a_name_that_ends_in_a_number_shows_as_it_is(
    browser: Browser, tmp_path: Path, name: str, title: str
) -> None:
    with gallery(browser, tmp_path) as page:
        page.goto(f"/?tag={name}", wait_until="domcontentloaded")
        wait_for_titles(page, [title])
        token = page.get_by_role("button", name=f"Filter {name} weghalen")
        expect(token).to_have_text(name)
        assert tags_in_address(page) == [name]

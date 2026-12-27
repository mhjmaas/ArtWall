"""Browser coverage for grouping the wall by something other than its folders."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.detail import position_of
from pages.filter_drawer import close_filters, collection, open_filters
from pages.wall import (
    artwork_at,
    first_heading,
    wait_for_artwork,
    wait_for_titles,
)
from pages.wall_menu import group_choice, menu, menu_button, open_menu
from support.described_works import filters_in_address, hang_works
from support.folder_walls import (
    DESKTOP,
    PHONE,
    heading_words,
    slider,
    wait_for_headings,
)
from support.server import running_server

WORKS: dict[str, dict[str, Any]] = {
    "Beach": {
        "artist": "Claude Monet",
        "tags": ["sea", "evening"],
        "collections": ["Boats", "Guest Room"],
    },
    "Cliff": {"artist": "Claude Monet", "tags": ["sea"], "collections": ["Boats"]},
    "Dune": {"artist": "Paul Signac", "tags": ["sea"]},
    "Elm": {"tags": ["trees"]},
}
BY_COLLECTION = ["Beach", "Cliff", "Beach", "Dune", "Elm"]


@contextmanager
def open_works(
    browser: Browser, tmp_path: Path, path: str = "/", **options: Any
) -> Iterator[Page]:
    """Open the wall with works that have artists, tags, and collections."""
    hang_works(tmp_path / "art", WORKS)
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(
            **{
                "base_url": base_url,
                "viewport": DESKTOP,
                "reduced_motion": "reduce",
                **options,
            }
        )
        page.request.post("/api/rescan")
        page.goto(path, wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def group_by(page: Page, name: str) -> None:
    """Group the wall by something else, and close the menu."""
    open_menu(page)
    group_choice(page, name).check()
    menu_button(page).click()


def titles(page: Page) -> list[str]:
    """Return the first word of every heading."""
    return [words[0] for words in heading_words(page)]


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_the_chosen_group_is_remembered(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """The wall starts by folder, and opens with the last choice from then on."""
    with open_works(browser, tmp_path, viewport=screen) as page:
        assert titles(page) == ["Monet and others"]
        open_menu(page)
        expect(group_choice(page, "Folder")).to_be_checked()
        group_choice(page, "Artist").check()
        first = first_heading(page)
        expect(first).to_have_text("Claude Monet")
        assert heading_words(page)[0] == ["Claude Monet", "2 works"]

        page.reload(wait_until="domcontentloaded")
        expect(first).to_have_text("Claude Monet")
        open_menu(page)
        expect(group_choice(page, "Artist")).to_be_checked()


def test_a_work_hangs_in_each_of_its_collections(
    browser: Browser, tmp_path: Path
) -> None:
    """Every collection is complete, and the map counts within it."""
    with open_works(browser, tmp_path) as page:
        group_by(page, "Collection")
        wait_for_titles(page, BY_COLLECTION)
        wait_for_headings(
            page,
            [
                ["Boats", "2 works"],
                ["Guest Room", "1 work"],
                ["In no collection", "2 works"],
            ],
        )
        control = slider(page)
        expect(control).to_have_attribute("aria-valuetext", "1 of 2, Boats")
        control.focus()
        page.keyboard.press("PageDown")
        expect(control).to_have_attribute("aria-valuetext", "1 of 1, Guest Room")
        expect(page.get_by_role("searchbox")).to_have_attribute(
            "placeholder", "Search 4 works"
        )


def test_an_artwork_stays_in_the_section_it_was_opened_in(
    browser: Browser, tmp_path: Path
) -> None:
    """Next goes on from there, also after a reload, and Back returns there."""
    with open_works(browser, tmp_path) as page:
        group_by(page, "Collection")
        wait_for_titles(page, BY_COLLECTION)
        position = position_of(page)
        heading = page.get_by_role("heading", level=1)

        artwork_at(page, 2).click()
        expect(position).to_have_text("Guest Room, 1 of 1")
        page.reload(wait_until="domcontentloaded")
        expect(position).to_have_text("Guest Room, 1 of 1")
        page.keyboard.press("ArrowRight")
        expect(heading).to_have_text("Dune")
        expect(position).to_have_text("In no collection, 1 of 2")
        page.keyboard.press("ArrowLeft")
        page.keyboard.press("ArrowLeft")
        expect(position).to_have_text("Boats, 2 of 2")
        expect(heading).to_have_text("Cliff")
        page.keyboard.press("ArrowLeft")
        expect(position).to_have_text("Boats, 1 of 2")
        expect(heading).to_have_text("Beach")

        page.get_by_role("link", name="Back to wall").click()
        wait_for_titles(page, BY_COLLECTION)


def test_a_favorite_joins_the_first_group_without_moving_the_page(
    browser: Browser, tmp_path: Path
) -> None:
    """Taking it off again leaves the artwork open, out of the Favorites alone."""
    with open_works(browser, tmp_path) as page:
        group_by(page, "Collection")
        wait_for_titles(page, BY_COLLECTION)
        position = position_of(page)
        artwork_at(page, 1).click()
        expect(position).to_have_text("Boats, 2 of 2")
        page.get_by_role("button", name="Favorite").click()
        back = page.get_by_role("link", name="Back to wall")
        expect(page.get_by_role("button", name="Favorite")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(position).to_have_text("Boats, 2 of 2")
        back.click()
        wait_for_titles(page, ["Cliff", *BY_COLLECTION])
        assert titles(page)[0] == "Favorites"

        artwork_at(page, 0).click()
        expect(position).to_have_text("Favorites, 1 of 1")
        page.get_by_role("button", name="Favorite").click()
        expect(position).to_have_text("No longer in this group")
        expect(page.get_by_role("heading", level=1)).to_have_text("Cliff")


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        (
            "artist=Paul+Signac&artist=Claude+Monet",
            [["Claude Monet", "2 works"], ["Paul Signac", "1 work"]],
        ),
        (
            "artist=Paul+Signac&artist=Claude+Monet&tag=sea",
            [
                ["Claude Monet", "tagged sea", "2 works"],
                ["Paul Signac", "tagged sea", "1 work"],
            ],
        ),
        (
            "collection=sidecar%3ABoats&artist=Claude+Monet",
            [["Boats", "by Claude Monet", "2 works"]],
        ),
        ("q=dune", [["Monet and others", "matching “dune”", "1 work"]]),
    ],
)
def test_picked_filters_make_the_groups(
    browser: Browser, tmp_path: Path, search: str, expected: list[list[str]]
) -> None:
    """The kind with the most picks does, and the rest stands under each heading."""
    with open_works(browser, tmp_path, f"/?{search}") as page:
        wait_for_headings(page, expected)
        open_menu(page)
        note = menu(page).get_by_text("Your filters make the groups now.")
        expect(note).to_be_visible(visible="q=" not in search)
        expect(group_choice(page, "Folder")).to_be_checked()


def test_a_saved_search_is_a_group_at_once(browser: Browser, tmp_path: Path) -> None:
    """The wall follows a search that is saved, and one that is deleted."""
    with open_works(browser, tmp_path) as page:
        group_by(page, "Collection")
        open_filters(page)
        page.get_by_role("searchbox").fill("dune")
        page.get_by_role("button", name="Save as collection").click()
        page.get_by_label("Collection name").fill("Dunes")
        page.keyboard.press("Enter")
        expect(first_heading(page)).to_have_text("Dunes")

        page.get_by_role("button", name="Clear", exact=True).click()
        collection(page, "Dunes", saved=True).check()
        page.get_by_role("button", name="Delete saved search").click()
        page.get_by_role("button", name="Delete", exact=True).click()
        close_filters(page)
        wait_for_titles(page, BY_COLLECTION)


def test_an_artwork_closes_once_it_does_not_match(
    browser: Browser, tmp_path: Path
) -> None:
    """Leaving the picked tag is leaving the wall, and not only one of its groups."""
    with open_works(browser, tmp_path, "/?tag=trees") as page:
        artwork_at(page, 0).click()
        expect(position_of(page)).to_have_text("trees, 1 of 1")
        elm = page.request.get("/api/art?q=elm").json()["items"][0]["id"]
        page.request.patch(f"/api/art/{elm}", data={"tags": []})
        reason = "The artwork you had open no longer matches the search and filters."
        expect(page.get_by_text(reason)).to_be_visible()


def test_choosing_a_group_keeps_the_filters(browser: Browser, tmp_path: Path) -> None:
    """Filters that name no group stay on, and the wall starts over."""
    with open_works(browser, tmp_path, "/?q=monet") as page:
        group_by(page, "Tag")
        expect(first_heading(page)).to_have_text("evening")
        wait_for_headings(
            page,
            [
                ["evening", "matching “monet”", "1 work"],
                ["sea", "matching “monet”", "3 works"],
                ["trees", "matching “monet”", "1 work"],
            ],
        )
        assert filters_in_address(page) == {"q": ["monet"]}


def test_a_random_work_opens_at_its_place(browser: Browser, tmp_path: Path) -> None:
    """Its position is one on the wall in the same groups."""
    with open_works(browser, tmp_path) as page:
        group_by(page, "Collection")
        wait_for_titles(page, BY_COLLECTION)
        for _ in range(4):
            page.get_by_role("button", name="Random work").click()
            expect(position_of(page)).to_have_text(
                re.compile(r"^(Boats|In no collection), \d of 2$")
            )
            page.get_by_role("link", name="Back to wall").click()
            wait_for_titles(page, BY_COLLECTION)

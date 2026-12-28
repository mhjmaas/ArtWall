"""Browser coverage for the wall that follows a switch to another language on another
page: it stays at the same work, with its filters on."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.language import choice_of, is_same_page, mark_page, speak
from pages.setup import open_part
from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import group_choice, open_menu
from pages.wall_place import expect_anchor, scroll_to
from support.files import make_image
from support.folder_walls import DESKTOP, heading_words
from support.server import running_server

ENGLISH_ORDER = ["Ancient Art", "Baroque", "Dutch Golden Age"]
DUTCH_ORDER = ["Barok", "Gouden Eeuw", "Kunst uit de oudheid"]
"""The same styles, of which the first one hangs last in Dutch."""


@contextmanager
def styled_wall(browser: Browser, tmp_path: Path) -> Iterator[tuple[Page, str]]:
    """Open a wall with twelve works of each style, grouped by it, and its address."""
    for style in range(3):
        for number in range(12):
            path = tmp_path / "art" / "All" / f"{style}-{number:02}.png"
            make_image(path, (style * 80, number * 20, 60))
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=DESKTOP, reduced_motion="reduce"
        )
        page.request.post("/api/rescan")
        for work in page.request.get("/api/art?limit=100").json()["items"]:
            style = ENGLISH_ORDER[int(work["filename"][0])]
            changes = {"style": style, "tags": ["harbour"]}
            assert page.request.patch(f"/api/art/{work['id']}", data=changes).ok
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page)
        group_choice(page, "Style").check()
        page.keyboard.press("Escape")
        page.locator("#wall").get_by_role("heading", name="Ancient Art").wait_for()
        yield page, base_url


def test_another_page_follows_and_stays_at_its_work(
    browser: Browser, tmp_path: Path
) -> None:
    """Its groups hang in another order."""
    with styled_wall(browser, tmp_path) as (page, base_url):
        mark_page(page)
        # In the second style, which is the first one in Dutch.
        place = scroll_to(page, 2400)
        settings = browser.new_page(base_url=base_url, viewport=DESKTOP)
        settings.goto("/setup/language", wait_until="domcontentloaded")

        in_view = {"Nederlands": "Barok", "English": "Baroque"}
        for name, order in (("Nederlands", DUTCH_ORDER), ("English", ENGLISH_ORDER)):
            choice_of(settings, name).check()

            baroque = page.locator("#wall").get_by_role("heading", name=in_view[name])
            expect(baroque).to_have_count(1)
            sections = page.request.get("/api/art/sections?group=style").json()
            assert [one["name"] for one in sections["sections"]] == order
            expect_anchor(page, place)
        assert is_same_page(page)


def test_filters_stay_on_under_their_new_names(
    browser: Browser, tmp_path: Path
) -> None:
    with styled_wall(browser, tmp_path) as (page, _):
        page.goto("/?tag=harbour")
        wait_for_artwork(page)
        place = scroll_to(page, 900)

        speak(page, "nl")

        page.wait_for_url("**/?tag=haven")
        off = page.get_by_role("button", name="Filter haven weghalen")
        expect(off).to_be_visible()
        assert [words[0] for words in heading_words(page)] == ["haven"]
        expect_anchor(page, place)

        # An address from before leads to the same wall, and is as it is now.
        page.goto("/?tag=harbour")
        page.wait_for_url("**/?tag=haven")
        expect(off).to_be_visible()
        off.click()
        page.wait_for_url(re.compile("/$"))


def test_the_start_of_the_wall_stays_in_view_too(
    browser: Browser, tmp_path: Path
) -> None:
    """The style that was the first is the last one in Dutch."""
    with styled_wall(browser, tmp_path) as (page, _):
        first = artwork_link(page, "0 00")
        expect(first).to_be_in_viewport()

        speak(page, "nl")

        expect(page.locator("#wall")).to_contain_text("Kunst uit de oudheid")
        expect(first).to_be_in_viewport()


def test_the_wall_is_where_it_was_after_settings(
    browser: Browser, tmp_path: Path
) -> None:
    with styled_wall(browser, tmp_path) as (page, _):
        page.goto("/?tag=harbour")
        wait_for_artwork(page)
        place = scroll_to(page, 900)
        open_menu(page).get_by_role("link", name="Settings").click()
        open_part(page, "Language")

        choice_of(page, "Nederlands").check()
        page.wait_for_url("**/setup/language?tag=haven")
        page.get_by_role("link", name="Terug naar de muur").click()

        page.wait_for_url("**/?tag=haven")
        expect_anchor(page, place)

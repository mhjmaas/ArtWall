"""The main ways through Artwall behind Home Assistant, whose gateway puts a prefix
before every address, decodes them twice, and refuses what looks like an attack."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.curator_model import connect_seeing
from pages.curator_notes import NO_MATCH, curate_again, open_notes, status
from pages.edit_form import button, open_form, text
from pages.filter_drawer import (
    close_filters,
    collection,
    favorites,
    folder,
    open_filters,
)
from pages.frames import swatch
from pages.lists import PANEL, name_of
from pages.lookup_panel import use_sources
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from pages.wall_menu import rescan_from_menu
from support.fake_frame import FakeFrame
from support.fake_model import open_model
from support.fake_source import BEDROOM, Museum
from support.files import make_image
from support.folder_walls import DESKTOP
from support.home_assistant import PREFIX, HomeAssistant, home_assistant
from support.museum_pictures import PICTURE_PATH, picture

AWKWARD = [
    "Concatenation (1962)",
    "No #1",
    "Tom & Jerry = 1+1",
    "What is it?",
    "Étude à l’été",
    "50%20 off",
    "100% wool",
]
"""Names that go wrong when an address is decoded once too often, and one that the
security filter takes for an attack, in the order of the wall."""


@contextmanager
def opened(browser: Browser, tmp_path: Path) -> Iterator[tuple[Page, HomeAssistant]]:
    """Open the wall of the awkward names, with the prefix but without the frame."""
    for number, name in enumerate(AWKWARD):
        path = tmp_path / "art" / "Odd #1? 100%" / f"{name}.png"
        make_image(path, (30 * number, 90, 60))
    with home_assistant(tmp_path / "art", tmp_path / "data") as house:
        page = browser.new_page(
            base_url=house.url, viewport=DESKTOP, reduced_motion="reduce"
        )
        page.goto(f"{house.artwall}/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page, house


def open_work(page: Page, title: str) -> None:
    """Open an artwork from the wall, and wait for its picture and its label."""
    artwork_link(page, title).click()
    page.get_by_role("heading", level=1, name=title, exact=True).wait_for()
    page.locator(".detail-label[aria-busy='false']").wait_for()


def back_to_wall(page: Page) -> None:
    page.get_by_role("link", name="Back to wall").click()
    wait_for_artwork(page)


def shown(page: Page, title: str) -> None:
    """Wait until the picture itself is there, not only its place."""
    page.wait_for_function(
        """(title) => [...document.images].some(
            (image) => image.alt === title && image.naturalWidth > 0)""",
        arg=title,
    )


def test_every_name_opens_and_everything_loads_through_the_gateway(
    browser: Browser, tmp_path: Path
) -> None:
    with opened(browser, tmp_path) as (page, house):
        asked: list[str] = []
        failed: list[str] = []
        page.on("request", lambda one: asked.append(one.url))
        page.on(
            "response",
            lambda one: failed.append(one.url) if one.status >= 400 else None,
        )
        page.reload(wait_until="domcontentloaded")
        wait_for_titles(page, AWKWARD)
        for title in AWKWARD:
            open_work(page, title)
            shown(page, title)
            page.reload(wait_until="domcontentloaded")
            page.get_by_role("heading", level=1, name=title, exact=True).wait_for()
            shown(page, title)
            back_to_wall(page)
        fonts = page.evaluate("document.fonts.ready.then((all) => all.size)")
        assert fonts > 0
        assert failed == []
        outside = [
            url
            for url in asked
            if urlsplit(url).scheme != "blob"
            and not url.startswith(f"{house.artwall}/")
        ]
        assert outside == []
        assert any(url.endswith(".woff2") for url in asked)


@pytest.mark.parametrize("title", AWKWARD)
def test_an_artwork_with_any_name_is_edited_and_favorited(
    browser: Browser, tmp_path: Path, title: str
) -> None:
    with opened(browser, tmp_path) as (page, _):
        open_work(page, title)
        page.get_by_role("button", name="Favorite", exact=True).click()
        page.get_by_role("button", name="Favorited").wait_for()
        open_form(page, "Add details")
        text(page, "Year").fill("1962")
        button(page, "Save details").click()
        expect(page.locator(".detail-label")).to_contain_text("1962")
        page.reload(wait_until="domcontentloaded")
        expect(page.locator(".detail-label")).to_contain_text("1962")
        page.get_by_role("button", name="Favorited").wait_for()

        back_to_wall(page)
        open_filters(page)
        favorites(page).check()
        close_filters(page)
        wait_for_titles(page, [title])


def test_filters_searches_and_saved_searches(browser: Browser, tmp_path: Path) -> None:
    make_image(tmp_path / "art" / "Plain" / "Sea.png", (10, 20, 30))
    with opened(browser, tmp_path) as (page, _):
        open_filters(page)
        folder(page, "Odd #1? 100%").check()
        button(page, "Save as collection").click()
        page.get_by_label("Collection name").fill("Odd & #1?")
        page.keyboard.press("Enter")
        expect(collection(page, "Odd & #1?", saved=True)).to_be_visible()
        close_filters(page)
        wait_for_titles(page, AWKWARD)
        page.wait_for_url("**/?folder=*")
        page.reload(wait_until="domcontentloaded")
        wait_for_titles(page, AWKWARD)


def test_a_search_that_looks_like_an_attack_still_works(
    browser: Browser, tmp_path: Path
) -> None:
    with opened(browser, tmp_path) as (page, _):
        search = page.get_by_role("searchbox")
        search.fill("Concatenation (1962)")
        wait_for_titles(page, ["Concatenation (1962)"])


def test_a_name_that_looks_like_an_attack_leaves_the_lists(
    browser: Browser, tmp_path: Path
) -> None:
    with opened(browser, tmp_path) as (page, house):
        name = "Concat (#1) 50%20?"
        added = page.request.post(
            f"{house.server}/api/lists/styles", data={"name": name}
        )
        assert added.ok, added.text()
        page.goto(f"{house.artwall}/setup", wait_until="domcontentloaded")
        page.get_by_role("button", name=PANEL).click()
        name_of(page, "Styles", name).click()
        button(page, "Remove this style").click()
        button(page, "Remove it").click()
        expect(name_of(page, "Styles", name)).to_have_count(0)


def test_a_scan_is_followed_live(browser: Browser, tmp_path: Path) -> None:
    with opened(browser, tmp_path) as (page, _):
        make_image(tmp_path / "art" / "Odd #1? 100%" / "Zebra.png", (1, 2, 3))
        rescan_from_menu(page)
        artwork_link(page, "Zebra").wait_for()


def test_an_artwork_with_an_awkward_name_is_sent(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with opened(browser, tmp_path) as (page, house):
        added = page.request.post(
            f"{house.server}/api/frames", data={"address": tv.address}
        )
        assert added.ok, added.text()
        page.reload(wait_until="domcontentloaded")
        for number, title in enumerate(["No #1", "Concatenation (1962)"], start=1):
            open_work(page, title)
            button(page, "Send to Frame").locator("visible=true").click()
            swatch(page, "None").wait_for()
            button(page, "Send now").locator("visible=true").click()
            page.get_by_text("Now on the Living Room Frame.").wait_for()
            assert len(tv.sent) == number
            back_to_wall(page)


def test_an_artwork_with_an_awkward_name_is_curated(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    museum.answers["/search"] = {
        "data": [BEDROOM, {**BEDROOM, "id": 100, "title": "The Blue Room"}]
    }
    museum.answers[PICTURE_PATH] = picture()
    with (
        open_model(script=NO_MATCH) as fake,
        opened(browser, tmp_path) as (page, house),
    ):
        arranging = browser.new_page(base_url=house.server)
        marked = arranging.request.put(
            "/api/folders/mark", data={"folder": "Odd #1? 100%", "kind": "art"}
        )
        assert marked.ok, marked.text()
        connect_seeing(arranging, fake)
        use_sources(arranging, museum, Museum="/search")
        open_work(page, "No #1")
        open_notes(page)
        curate_again(page)
        expect(status(page)).to_have_text("Unable to match")


@pytest.mark.parametrize(
    "address",
    ["/setup/folders", "/setup/model", "/curator", "/sources", "/sources/new"],
)
def test_the_other_pages_open_at_their_own_address(
    browser: Browser, tmp_path: Path, address: str
) -> None:
    with opened(browser, tmp_path) as (page, house):
        page.goto(f"{house.artwall}{address}", wait_until="domcontentloaded")
        page.get_by_role("heading", level=1).wait_for()
        assert urlsplit(page.url).path == f"{PREFIX}{address}"

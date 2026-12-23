"""Browser coverage for curating a selection or everything again: where it is
offered, what the user chooses, and what the panel tells before anything starts."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.curate_again import check, panel, waiting
from pages.curator_queue import (
    curator_ready,
    ledge,
    progress,
    start_run,
    telling,
)
from pages.filter_drawer import close_filters, drawer, open_filters
from pages.wall import wait_for_artwork
from pages.wall_menu import curator_link, open_menu
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE, TABLET


@contextmanager
def wall_ready(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    museum: Museum,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """The wall of a server whose queue is paused, with two works of art, one of
    which the user checked, and another picture."""
    with curator_ready(browser, art_root, data_dir, museum, screen) as (page, _):
        nested = {"folder": "Albums/Nested", "kind": "other"}
        assert page.request.put("/api/folders/mark", data=nested).ok
        assert page.request.post("/api/curator/queue/pause").ok
        check(page, "Dawn")
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


@contextmanager
def asked_about_everything(
    browser: Browser, art_root: Path, data_dir: Path, museum: Museum
) -> Iterator[Page]:
    """The panel for all art, opened from the Curator's page once the Curator is done
    with two works of art, one of which the user checked. The queue is paused then,
    so that what is added waits in it."""
    with curator_ready(browser, art_root, data_dir, museum, held=False) as (page, _):
        nested = {"folder": "Albums/Nested", "kind": "other"}
        assert page.request.put("/api/folders/mark", data=nested).ok
        check(page, "Dawn")
        start_run(page)
        page.goto("/curator", wait_until="domcontentloaded")
        ledge(page).get_by_role("button", name="Curate again").click()
        panel(page).wait_for()
        assert page.request.post("/api/curator/queue/pause").ok
        yield page


def test_the_panel_for_all_art_starts_with_everything_chosen(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with asked_about_everything(browser, art_root, tmp_path / "data", museum) as page:
        asking = panel(page)
        expect(asking.get_by_role("heading")).to_have_text("Curate all 2 works of art")
        for part in ("Details from your sources", "Style", "Tags", "Collections"):
            expect(asking.get_by_role("checkbox", name=part)).to_be_checked()
        expect(asking.get_by_role("radio", name="Only what is missing")).to_be_checked()
        also = asking.get_by_role("checkbox", name="Also works I checked")
        expect(also).not_to_be_checked()
        expect(asking).to_contain_text("1 work is left out.")


def test_the_panel_says_what_will_happen_and_for_how_many_works(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with asked_about_everything(browser, art_root, tmp_path / "data", museum) as page:
        asking = panel(page)
        told = asking.get_by_role("status")
        expect(told).to_have_text(
            "The Curator will fill in what is missing in 1 work of art."
        )

        asking.get_by_role("radio", name="All of it again").check()
        asking.get_by_role("checkbox", name="Also works I checked").check()

        expect(told).to_have_text(
            "The Curator will look at 2 works of art again. It replaces what came"
            " from your files, your sources, or itself, but only with something"
            " better."
        )
        expect(asking).to_contain_text("Your own values in them still stay.")


def test_adding_the_works_queues_them_and_opens_the_curator(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with asked_about_everything(browser, art_root, tmp_path / "data", museum) as page:
        asking = panel(page)
        asking.get_by_role("checkbox", name="Details from your sources").uncheck()

        asking.get_by_role("button", name="Add to the queue").click()

        expect(page).to_have_url(re.compile(r"/curator(\?|$)"))
        assert waiting(page) == 1


def test_cancel_escape_and_a_press_beside_close_the_panel_and_queue_nothing(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_ready(browser, art_root, tmp_path / "data", museum) as page:
        page.goto("/?q=Sunset", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page).get_by_role("button", name="Curate this work").click()
        panel(page).get_by_role("button", name="Cancel").click()
        expect(panel(page)).to_be_hidden()

        open_menu(page).get_by_role("button", name="Curate this work").click()
        expect(panel(page)).to_be_focused()
        page.keyboard.press("Escape")
        expect(panel(page)).to_be_hidden()

        open_menu(page).get_by_role("button", name="Curate this work").click()
        page.mouse.click(40, 40)

        expect(panel(page)).to_be_hidden()
        assert waiting(page) == 0


def test_with_a_search_the_drawer_and_the_menu_offer_to_curate_these(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_ready(browser, art_root, tmp_path / "data", museum) as page:
        page.goto("/?q=Sunset", wait_until="domcontentloaded")
        wait_for_artwork(page)
        expect(
            open_menu(page).get_by_role("button", name="Curate this work")
        ).to_be_visible()
        page.keyboard.press("Escape")

        open_filters(page).get_by_role("button", name="Curate these").click()

        expect(drawer(page)).to_be_hidden()
        asking = panel(page)
        expect(asking.get_by_role("heading")).to_have_text("Curate this work")
        asking.get_by_role("button", name="Add to the queue").click()
        expect(page).to_have_url(re.compile(r"/curator(\?|$)"))
        assert waiting(page) == 1


def test_once_everything_is_curated_the_curator_offers_to_curate_again(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(
        browser, art_root, tmp_path / "data", museum, held=False
    ) as (page, _):
        start_run(page)
        page.goto("/curator", wait_until="domcontentloaded")
        expect(progress(page).get_by_role("heading", level=1)).to_have_text(
            "Everything is curated"
        )

        ledge(page).get_by_role("button", name="Curate again").click()

        expect(page).to_have_url(re.compile(r"/(\?|$)"))
        expect(panel(page).get_by_role("heading")).to_have_text(
            "Curate all 3 works of art"
        )


@pytest.mark.parametrize(
    ("state", "offered"),
    [
        ("not-started", False),
        ("working", True),
        ("pausing", True),
        ("paused", True),
        ("lost", True),
        ("done", False),
    ],
)
def test_until_it_is_done_the_curator_offers_to_curate_everything_again(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    state: str,
    offered: bool,
) -> None:
    """The panel asks about all art, also with filters on the wall behind it."""
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        told = page.request.get("/api/curator/queue").json()
        telling(page, {**told, "state": state})
        page.goto("/?q=Sunset", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page)
        curator_link(page).click()
        progress(page).wait_for()
        everything = progress(page).get_by_role(
            "button", name="Curate everything again"
        )
        expect(everything).to_have_count(int(offered))
        if offered:
            everything.click()
            expect(page).to_have_url(re.compile(r"/\?q=Sunset$"))
            expect(panel(page)).to_be_focused()
            expect(panel(page).get_by_role("heading")).to_have_text(
                "Curate all 3 works of art"
            )


def test_on_a_phone_the_menu_offers_it_and_the_panel_fits(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_ready(browser, art_root, tmp_path / "data", museum, PHONE) as page:
        page.goto("/?q=Sunset", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_filters(page)
        expect(drawer(page).get_by_role("button", name="Curate these")).to_have_count(0)
        close_filters(page)

        open_menu(page).get_by_role("button", name="Curate this work").click()

        asking = panel(page)
        expect(asking.get_by_role("button", name="Add to the queue")).to_be_visible()
        box = asking.bounding_box()
        assert box is not None and box["x"] >= 0
        assert box["x"] + box["width"] <= PHONE["width"]
        assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
        asking.get_by_role("button", name="Add to the queue").click()
        expect(page).to_have_url(re.compile(r"/curator(\?|$)"))


def test_on_a_tablet_the_drawer_offers_it(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_ready(browser, art_root, tmp_path / "data", museum, TABLET) as page:
        page.goto("/?q=Sunset", wait_until="domcontentloaded")
        wait_for_artwork(page)

        open_filters(page).get_by_role("button", name="Curate these").click()

        expect(panel(page).get_by_role("heading")).to_have_text("Curate this work")

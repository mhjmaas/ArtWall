"""Browser coverage for following an order for translations: the Curator's page, the ledge
and the menu, what did not work, and the wall with those works."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.curator_model import connect_seeing
from pages.curator_queue import chip, ledge, now, progress, try_again
from pages.filter_drawer import open_filters
from pages.language import speak
from pages.lookup_panel import use_sources
from pages.translations import with_matches
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from pages.wall_menu import open_menu
from support.fake_model import FakeModel, open_model
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE
from support.waiting import wait_until

WORKS = ("The Bridge", "The Harvest", "The Quay")
Opened = tuple[Page, FakeModel]


@pytest.fixture(params=[DESKTOP], ids=["desktop"])
def switched(
    browser: Browser,
    tmp_path: Path,
    request: pytest.FixtureRequest,
    museum: Museum,
) -> Iterator[Opened]:
    """Three works that lack Dutch, in an Artwall that is back in English, and a model
    that cannot translate one of them."""
    with (
        open_model(script=[], translates=True) as model,
        with_matches(browser, tmp_path, *WORKS, screen=request.param) as (page, _, _),
    ):
        use_sources(page, museum, with_wikidata=True)
        connect_seeing(page, model)
        speak(page, "nl")
        speak(page, "en")
        model.cannot_translate = "The Quay"
        try:
            yield page, model
        finally:
            model.gate.set()


def order(page: Page) -> None:
    assert page.request.post("/api/translations", data={"language": "nl"}).ok


def heading(page: Page, words: str) -> None:
    # Translating three works takes a few seconds beside other tests.
    expect(progress(page).get_by_role("heading", level=1)).to_have_text(
        words, timeout=20_000
    )


@pytest.mark.parametrize("switched", [DESKTOP, PHONE], indirect=True)
def test_the_page_follows_an_order_to_its_end_and_tells_what_failed(
    switched: Opened,
) -> None:
    page, model = switched
    model.hold_before = 0
    page.goto("/curator", wait_until="domcontentloaded")
    heading(page, "The Curator has not started yet")
    order(page)

    heading(page, "The Curator is translating")
    expect(progress(page)).to_contain_text("To Dutch")
    expect(progress(page)).to_contain_text("0 of 3 works")
    expect(now(page)).to_contain_text("Now translating")
    ledge(page).get_by_role("button", name="Pause").click()
    heading(page, "The Curator is pausing")
    model.gate.set()
    heading(page, "The Curator is paused")
    expect(progress(page)).to_contain_text(
        "It goes on translating to Dutch where it stopped."
    )
    ledge(page).get_by_role("button", name="Continue").click()

    heading(page, "Translating is done")
    problem = "1 work could not be translated to Dutch. It keeps its English."
    expect(progress(page)).to_contain_text("2 works")
    expect(progress(page)).to_contain_text(problem)
    page.reload(wait_until="domcontentloaded")
    heading(page, "Translating is done")
    expect(progress(page)).to_contain_text(problem)


def test_the_works_that_failed_hang_alone_until_the_filter_goes(
    switched: Opened,
) -> None:
    page, _ = switched
    order(page)
    page.goto("/curator", wait_until="domcontentloaded")
    heading(page, "Translating is done")
    page.evaluate("window.samePage = true")

    progress(page).get_by_role("link", name="Show it").click()

    wait_for_titles(page, ["The Quay"])
    expect(page).to_have_url("/?untranslated=nl")
    page.go_back(wait_until="commit")
    heading(page, "Translating is done")
    page.go_forward(wait_until="commit")
    wait_for_titles(page, ["The Quay"])
    assert page.evaluate("window.samePage")

    # Its address works in the other language too.
    speak(page, "nl")
    page.reload(wait_until="domcontentloaded")
    wait_for_titles(page, ["The Quay"])
    speak(page, "en")
    page.reload(wait_until="domcontentloaded")
    wait_for_titles(page, ["The Quay"])

    open_filters(page)
    page.get_by_role("button", name="Not translated to Dutch").first.click()

    expect(artwork_link(page, "The Harvest")).to_be_visible()
    expect(page).to_have_url("/")


def test_trying_again_with_the_keyboard_orders_only_those(switched: Opened) -> None:
    page, model = switched
    order(page)
    page.goto("/curator", wait_until="domcontentloaded")
    heading(page, "Translating is done")
    model.cannot_translate = None
    model.hold_before = 0

    try_again(page).focus()
    page.keyboard.press("Enter")

    heading(page, "The Curator is translating")
    expect(progress(page)).to_contain_text("0 of 1 works")
    expect(progress(page).get_by_role("heading", level=1)).to_be_focused()
    expect(try_again(page)).to_have_count(0)
    model.gate.set()
    heading(page, "Translating is done")
    expect(try_again(page)).to_have_count(0)


def test_the_ledge_and_the_menu_tell_the_same(switched: Opened) -> None:
    page, model = switched
    model.hold_before = 0
    order(page)
    page.goto("/", wait_until="domcontentloaded")
    wait_for_artwork(page)

    expect(chip(page)).to_have_text("Translating, 0%", timeout=20_000)
    menu = open_menu(page)
    expect(menu).to_contain_text("Translating")
    expect(menu).to_contain_text("0 of 3 works")
    menu.get_by_role("button", name="Pause").click()
    expect(menu).to_contain_text("Pausing, after the works it is busy with")
    model.gate.set()
    expect(chip(page)).to_have_text("Curator paused")


def test_an_order_without_a_model_leads_to_connecting_one(switched: Opened) -> None:
    page, model = switched
    model.hold_before = 0
    order(page)
    page.goto("/curator", wait_until="domcontentloaded")
    heading(page, "The Curator is translating")

    assert page.request.delete("/api/curator/model").ok

    expect(page.get_by_role("heading", name="The Curator has no model")).to_be_visible(
        timeout=20_000
    )
    expect(page.get_by_role("main")).to_contain_text(
        "It goes on translating to Dutch once a model is connected."
    )
    page.get_by_role("button", name="Connect a model").click()
    expect(page).to_have_url("/setup/model")


def test_after_stopping_nothing_says_that_it_curates(switched: Opened) -> None:
    """While it finishes the work that it was at."""
    page, model = switched
    model.hold_before = 0
    page.goto("/curator", wait_until="domcontentloaded")
    heading(page, "The Curator has not started yet")
    before = len(model.requests)
    order(page)
    wait_until(page, lambda: len(model.requests) > before, "a request to the model")
    heading(page, "The Curator is translating")

    assert page.request.delete("/api/translations").ok

    expect(progress(page)).to_contain_text(
        "To Dutch. It finishes what it is at, and then stops."
    )
    heading(page, "The Curator is translating")
    page.goto("/", wait_until="domcontentloaded")
    wait_for_artwork(page)
    expect(chip(page)).to_have_text("Translating")
    expect(open_menu(page)).to_contain_text("Translating")
    model.gate.set()
    expect(chip(page)).to_have_count(0, timeout=20_000)

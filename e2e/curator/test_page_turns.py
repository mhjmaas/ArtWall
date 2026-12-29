"""Browser coverage for the ways from the Curator's page to Settings, to a work, and to
the wall with some of the art."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.curate_again import panel
from pages.curator_queue import curator_ready, ledge, progress, start_run
from pages.page_turns import arrived, turns, watch_turns
from pages.setup import title
from pages.wall import wait_for_artwork
from pages.wall_menu import curator_link, open_menu
from support.fake_source import Museum
from support.waiting import wait_until


@pytest.fixture
def done(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> Iterator[Page]:
    """The Curator's page, opened from the wall, once all art is curated. From then on
    things move."""
    with curator_ready(
        browser, art_root, tmp_path / "data", museum, held=False
    ) as (page, _):
        start_run(page)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page)
        curator_link(page).click()
        ledge(page).get_by_role("button", name="Curate again").wait_for()
        page.emulate_media(reduced_motion="no-preference")
        watch_turns(page)
        yield page


def test_settings_takes_the_place_of_the_labels(done: Page) -> None:
    ledge(done).get_by_role("button", name="Model").click()
    expect(title(done)).to_have_text("The Curator’s model")
    [turn] = turns(done, 1)
    assert (turn["sunk"], turn["aside"]) == (1, [])
    assert arrived(done, ".setup-main")


def test_a_finished_work_comes_closer_and_recedes_again(done: Page) -> None:
    progress(done).locator(".queue-done a").first.click()
    done.locator(".detail-picture").wait_for()
    assert turns(done, 1)[0]["sunk"] == 1
    done.locator(".detail-picture[data-arrives]").wait_for()
    assert arrived(done, ".detail-side")

    done.go_back()
    progress(done).wait_for()
    assert turns(done, 2)[-1]["closed"] == 1
    assert arrived(done, ".curator-main")


def test_a_selection_comes_in_once_it_has_loaded(done: Page) -> None:
    """The wall hangs something else, which takes a moment."""
    held: list[Route] = []
    waiting = True
    done.route(
        "**/api/art?*",
        lambda route: held.append(route) if waiting else route.continue_(),
    )
    progress(done).locator("a[href*='?']").first.click()
    wait_until(done, lambda: bool(held), "the request for the art")
    # The labels do not wait for it.
    assert turns(done, 1)[0]["sunk"] == 1
    waiting = False
    for route in held:
        route.continue_()
    done.wait_for_function(
        """() => document.getAnimations().some(({ id, effect }) =>
            id === 'hang' && effect.target.matches('#wall a'))"""
    )
    wait_for_artwork(done)


def test_the_panel_to_curate_again_opens_over_the_art_that_comes(done: Page) -> None:
    ledge(done).get_by_role("button", name="Curate again").click()
    panel(done).get_by_role("radio", name="All of it again").check()
    assert turns(done, 1)[0]["coming"]
    panel(done).get_by_role("button", name="Add to the queue").click()
    expect(progress(done)).to_be_visible()
    assert turns(done, 2)[-1]["aside"]

    done.keyboard.press("Escape")
    wait_for_artwork(done)
    turns(done, 3)
    expect(panel(done)).to_have_count(0)

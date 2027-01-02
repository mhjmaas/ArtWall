"""Browser coverage for the Curator's part of the menu: what it tells in each state,
pausing and going on, and curating what the filters choose."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.curator_queue import curator_ready, start_run, telling
from pages.wall import wait_for_artwork
from pages.wall_menu import curator_link, curator_part, menu, open_menu
from support.fake_source import Museum
from support.folder_walls import LANDSCAPE_PHONE, PHONE, SMALL_PHONE
from support.told import refusal
from support.waiting import next_frames

FOUR_DAYS = 4 * 24 * 60 * 60
PROGRESS = "14,920 of 73,480 works"
GROUND = "part => getComputedStyle(part).backgroundColor"
GAP_BELOW = """part => part.nextElementSibling.getBoundingClientRect().top
    - part.getBoundingClientRect().bottom"""
ACTIONS = re.compile("^(Pause|Continue|Try again)$")


def open_wall(page: Page, path: str = "/") -> None:
    """Open the wall, and the menu on it."""
    page.goto(path, wait_until="domcontentloaded")
    wait_for_artwork(page)
    open_menu(page)


@pytest.mark.parametrize(
    ("state", "line", "action"),
    [
        ({"state": "not-started"}, "Not started yet", None),
        (
            {"state": "working", "seconds_left": FOUR_DAYS},
            "Working, about 4 days left",
            "Pause",
        ),
        ({"state": "working", "seconds_left": None}, "Working", "Pause"),
        (
            {"state": "working", "seconds_left": 20},
            "Working, less than a minute left",
            "Pause",
        ),
        ({"state": "pausing"}, "Pausing, after the works it is busy with", None),
        ({"state": "paused"}, "Paused", "Continue"),
        ({"state": "lost"}, "The model does not answer", "Try again"),
        ({"state": "done"}, "Up to date, with fake-vl-8b", None),
    ],
    ids=lambda value: value["state"] if isinstance(value, dict) else None,
)
def test_the_menu_tells_what_the_curator_does(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    state: dict[str, Any],
    line: str,
    action: str | None,
) -> None:
    """The line describes the way to its page, whose name stays the same."""
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        told = page.request.get("/api/curator/queue").json()
        telling(page, {**told, "done": 14920, "of": 73480, **state})
        open_wall(page)

        expect(curator_link(page)).to_have_accessible_description(line)
        under_way = state["state"] in ("working", "pausing", "paused", "lost")
        expect(menu(page).get_by_text(PROGRESS)).to_have_count(int(under_way))
        bar = menu(page).get_by_role("img", name="20.3 percent done")
        expect(bar).to_have_count(int(under_way))
        offered = menu(page).get_by_role("button", name=ACTIONS)
        expect(offered).to_have_text([action] if action else [])
        # Without filters, that is on the Curator's page.
        curate = menu(page).get_by_role("button", name=re.compile("^Curate"))
        expect(curate).to_have_count(0)


def test_pausing_and_going_on_from_the_menu(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The keyboard stays in the menu when the button that it pressed is gone."""
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, fake):
        start_run(page)
        open_wall(page)
        pause = menu(page).get_by_role("button", name="Pause")
        pause.focus()
        page.keyboard.press("Enter")

        expect(curator_link(page)).to_have_accessible_description(
            "Pausing, after the works it is busy with"
        )
        expect(pause).to_have_count(0)
        expect(curator_link(page)).to_be_focused()
        fake.gate.set()
        expect(curator_link(page)).to_have_accessible_description("Paused")

        menu(page).get_by_role("button", name="Continue").click()
        expect(curator_link(page)).to_have_accessible_description(
            "Up to date, with fake-vl-8b"
        )
        curator_link(page).click()
        done = page.get_by_role("heading", name="Everything is curated")
        expect(done).to_be_visible()


def test_all_of_the_curators_part_leads_to_its_page(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Its ground on hover reaches as far as the link, and "Pause" stays a button."""
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        told = page.request.get("/api/curator/queue").json()
        telling(page, {**told, "state": "working", "done": 14920, "of": 73480})
        open_wall(page)
        part = curator_part(page)
        before = part.evaluate(GROUND)
        box = menu(page).get_by_text(PROGRESS).bounding_box()
        assert box is not None

        page.mouse.move(box["x"] + 5, box["y"] + box["height"] / 2)
        expect(part).not_to_have_css("background-color", before)
        assert part.evaluate(GAP_BELOW) < 1
        menu(page).get_by_role("button", name="Pause").hover()
        expect(part).to_have_css("background-color", before)

        page.mouse.click(box["x"] + 5, box["y"] + box["height"] / 2)
        working = page.get_by_role("heading", name="The Curator is working")
        expect(working).to_be_visible()
        expect(menu(page)).to_have_count(0)


def test_an_action_is_sent_once_and_says_why_it_failed(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        start_run(page)
        open_wall(page)
        held: list[Route] = []
        page.route("**/api/curator/queue/pause", held.append)
        pause = menu(page).get_by_role("button", name="Pause")
        with page.expect_request("**/api/curator/queue/pause"):
            pause.click()
        expect(pause).to_have_attribute("aria-busy", "true")
        pause.click()
        next_frames(page)
        assert len(held) == 1

        held[0].fulfill(status=500, json=refusal("request-left"))

        expect(menu(page).get_by_role("alert")).to_contain_text(
            "The Curator could not do that."
        )
        expect(pause).to_have_attribute("aria-busy", "false")

        # Once the state is another one, that says nothing any more.
        assert page.request.post("/api/curator/queue/pause").ok
        expect(pause).to_have_count(0)
        expect(menu(page).get_by_role("alert")).to_have_count(0)


def test_a_long_name_of_a_model_stays_on_its_line(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(
        browser, art_root, tmp_path / "data", museum, screen=PHONE, held=False
    ) as (page, _):
        name = "a-community/" + "A-Very-Long-Name-" * 5
        stored = page.request.get("/api/curator/model").json()
        page.route(
            "**/api/curator/model",
            lambda route: route.fulfill(json={**stored, "model": name}),
        )
        told = page.request.get("/api/curator/queue").json()
        telling(page, {**told, "state": "done"})
        open_wall(page)

        expect(curator_link(page)).to_have_accessible_description(
            f"Up to date, with {name}"
        )
        box = curator_link(page).bounding_box()
        assert box is not None and box["height"] < 66
        assert menu(page).evaluate("menu => menu.scrollWidth <= menu.clientWidth")


@pytest.mark.parametrize("screen", [SMALL_PHONE, LANDSCAPE_PHONE])
def test_all_of_it_shows_on_small_screens_while_the_curator_works(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum, screen=screen) as (
        page,
        _,
    ):
        start_run(page)
        open_wall(page)
        expect(menu(page).get_by_role("button", name="Pause")).to_be_visible()
        assert menu(page).evaluate("menu => menu.scrollHeight <= menu.clientHeight")


def test_with_filters_the_menu_offers_to_curate_these_works(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Also while the Curator works."""
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        start_run(page)
        open_wall(page, "/?folder=Albums")
        expect(menu(page).get_by_role("button", name="Pause")).to_be_visible()

        menu(page).get_by_role("button", name="Curate these 3 works").click()

        expect(page.get_by_role("dialog", name="Curate works")).to_be_visible()
        expect(menu(page)).to_have_count(0)


def test_with_filters_that_match_nothing_there_is_nothing_to_curate(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        page.goto("/?q=zzzz", wait_until="domcontentloaded")
        page.get_by_role("heading", name="Nothing here matches").wait_for()
        open_menu(page)

        expect(curator_link(page)).to_have_accessible_description("Not started yet")
        curate = menu(page).get_by_role("button", name=re.compile("^Curate"))
        expect(curate).to_have_count(0)

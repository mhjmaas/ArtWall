"""Every step of the first-time setup, with art, without any, and with a model."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Page

from pages.curator_notes import MATCH
from pages.curator_queue import now, telling
from pages.first_setup import (
    go_to,
    panel,
    ready_to_try,
    tried,
    ways_to_a_picture,
    why_stopped,
)
from pages.lookup_panel import use_sources
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.files import make_image
from support.scan_events import CHANGED_SCAN_EVENTS
from support.told import refusal
from walk.place import Place, Stage, Visit
from walk.screens.artwork import OF_THE_BEDROOM
from walk.screens.curator import OF_THE_MODEL
from walk.stages import stage


@contextmanager
def _to_try(tmp_path: Path) -> Iterator[Stage]:
    """An Artwall with a few works that the Curator can try, and only the museum."""
    for number in range(5):
        room = tmp_path / "art" / "Rooms" / f"Room {number}.jpg"
        make_image(room, (number * 20, 90, 9))
    with stage(tmp_path, {}, setup_finished=False) as around:
        around.model.script, around.model.hold_before = MATCH, 1
        yield around


SETUP = Place("first-setup", lambda tmp_path: stage(tmp_path, setup_finished=False))
EMPTY_SETUP = Place(
    "first-setup-without-art",
    lambda tmp_path: stage(tmp_path, {}, setup_finished=False),
)
TRYING = Place("trying-works", _to_try, names=OF_THE_MODEL + OF_THE_BEDROOM)


def _step(visit: Visit, step: str) -> Page:
    go_to(visit.page, step)
    panel(visit.page).get_by_role("heading").first.wait_for()
    return visit.page


@SETUP.screen
def step_language(visit: Visit) -> None:
    _step(visit, "language")


@SETUP.screen
def step_language_as_home_assistant(visit: Visit) -> None:
    """It says so once the page is in the language that Home Assistant was in."""
    answer = {
        "chosen": "en",
        "is_chosen": True,
        "because_of_home_assistant": "nl",
    }
    visit.page.route("**/api/language", lambda route: route.fulfill(json=answer))
    _step(visit, "language")


@SETUP.screen
def step_language_not_kept(visit: Visit) -> None:
    visit.page.route(
        "**/api/language",
        lambda route: route.fulfill(status=422, json=refusal("language-not-offered")),
    )
    _step(visit, "language")
    visit.page.get_by_role("alert").wait_for()


@SETUP.screen
def step_language_without_an_answer(visit: Visit) -> None:
    visit.hold("**/api/language")
    _step(visit, "language")
    visit.page.get_by_role("alert").wait_for()


@SETUP.screen
def step_folders(visit: Visit) -> None:
    _step(visit, "folders")


@SETUP.screen
def step_folders_while_scanning(visit: Visit) -> None:
    page = visit.page
    page.add_init_script(CHANGED_SCAN_EVENTS)
    page.add_init_script(
        "window.told = { status: 'scanning', committed_at: null, scanned: 31402,"
        " snapshot: null, count: 0 }"
    )
    go_to(page, "folders")
    page.get_by_text("31,402 pictures found").wait_for()


@SETUP.screen
def step_frame(visit: Visit) -> None:
    _step(visit, "frame")


@SETUP.screen
def step_model(visit: Visit) -> None:
    _step(visit, "model")


@SETUP.screen
def step_sources(visit: Visit) -> None:
    _step(visit, "sources")


@SETUP.screen
def step_lists(visit: Visit) -> None:
    _step(visit, "lists")


@SETUP.screen
def step_ready(visit: Visit) -> None:
    _step(visit, "ready")


@SETUP.screen
def not_finished(visit: Visit) -> None:
    page = _step(visit, "ready")
    page.route(
        "**/api/first-setup/finish",
        lambda route: route.fulfill(status=409, json=refusal("no-model")),
    )
    page.get_by_role("button", name="Go to the wall").click()
    page.get_by_role("alert").wait_for()


@SETUP.screen
def menu_while_it_is_not_finished(visit: Visit) -> None:
    page = _step(visit, "lists")
    page.get_by_role("button", name="Finish later").click()
    wait_for_artwork(page)
    open_menu(page).get_by_role("link", name="Finish setting up").wait_for()


@EMPTY_SETUP.screen
def step_folders_without_art(visit: Visit) -> None:
    go_to(visit.page, "folders")
    ways_to_a_picture(visit.page).wait_for()


@EMPTY_SETUP.screen
def step_ready_without_art(visit: Visit) -> None:
    _step(visit, "ready")


@TRYING.screen
def before_trying(visit: Visit) -> None:
    use_sources(visit.page, visit.stage.museum, Museum="/search")
    visit.page.goto("/", wait_until="domcontentloaded")
    ready_to_try(visit.page, visit.stage.model)
    visit.page.get_by_role("button", name="Try 5 works first").wait_for()


@TRYING.screen
def trying(visit: Visit) -> None:
    before_trying(visit)
    visit.page.get_by_role("button", name="Try 5 works first").click()
    now(visit.page).get_by_text("Searched").first.wait_for()


def _stopped(visit: Visit, state: str) -> None:
    page = visit.page
    status = page.request.get("/api/curator/queue").json()
    telling(page, {**status, "state": state, "busy": []})
    page.goto("/first-setup", wait_until="domcontentloaded")
    why_stopped(page).wait_for()


@TRYING.screen
def trying_without_an_answer(visit: Visit) -> None:
    _stopped(visit, "lost")


@TRYING.screen
def trying_while_paused(visit: Visit) -> None:
    _stopped(visit, "paused")


@TRYING.screen
def tried_works(visit: Visit) -> None:
    visit.stage.model.gate.set()
    visit.page.goto("/first-setup", wait_until="domcontentloaded")
    tried(visit.page).nth(4).wait_for()

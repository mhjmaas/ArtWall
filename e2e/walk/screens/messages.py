"""What the wall says when something is going on, or went wrong."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Page

from pages.dropping import Drag, all_words, drop, middle
from pages.filter_drawer import open_filters
from pages.wall import wait_for_artwork, wall_notice
from pages.wall_menu import menu, open_menu
from support.scan_events import CHANGED_SCAN_EVENTS
from support.told import told
from walk.place import Place, Stage, Visit
from walk.screens.wall import to_wall
from walk.stages import stage


@contextmanager
def _missing_two(tmp_path: Path) -> Iterator[Stage]:
    """An Artwall that misses two of its works."""
    with stage(tmp_path) as around:
        for name in ("Harbor", "Poppies"):
            (around.art_root / "Coast" / f"{name}.png").unlink()
        yield around


MESSAGES = Place("messages", _missing_two)
EMPTY = Place("empty-wall", lambda tmp_path: stage(tmp_path, {}))


def _told(visit: Visit, **status: Any) -> Page:
    """Open the wall, which hears this about the scans."""
    page = visit.page
    page.add_init_script(CHANGED_SCAN_EVENTS)
    page.goto("/", wait_until="domcontentloaded")
    page.wait_for_function("!!window.tell")
    page.evaluate("(status) => tell(status)", status)
    return page


FAILED = {"status": "failed", "error": told("no-art-found")}


@MESSAGES.screen
def missing_works(visit: Visit) -> None:
    page = to_wall(visit)
    visit.page.request.post("/api/rescan")
    open_menu(page).get_by_text("works are missing").wait_for()


@MESSAGES.screen
def removing_missing_works(visit: Visit) -> None:
    missing_works(visit)
    menu(visit.page).get_by_role("button", name="Remove for good").click()
    visit.page.get_by_role("alertdialog").wait_for()


@MESSAGES.screen
def art_changes(visit: Visit) -> None:
    wall_notice(_told(visit, changing=True)).wait_for()


@MESSAGES.screen
def scanning(visit: Visit) -> None:
    page = _told(visit, status="scanning", scanned=1240)
    open_menu(page).get_by_text("so far").wait_for()


@MESSAGES.screen
def scan_failed(visit: Visit) -> None:
    wall_notice(_told(visit, **FAILED)).wait_for()


@MESSAGES.screen
def scan_failed_in_the_menu(visit: Visit) -> None:
    page = _told(visit, **FAILED)
    open_menu(page).get_by_text("No art was found").wait_for()


@MESSAGES.screen
def wall_may_be_behind(visit: Visit) -> None:
    page = _told(visit, stale=True)
    open_menu(page).get_by_text("may not be on the wall yet").wait_for()


@MESSAGES.screen
def changes_are_not_noticed(visit: Visit) -> None:
    page = _told(visit, stale=True, watch_error="Too many folders")
    open_menu(page).get_by_text("cannot notice changes").wait_for()


@MESSAGES.screen
def wall_not_loaded(visit: Visit) -> None:
    page = visit.page
    page.route("**/api/art?*", lambda route: route.fulfill(status=500))
    page.goto("/", wait_until="domcontentloaded")
    page.get_by_role("heading", name="The wall could not be loaded").wait_for()


@MESSAGES.screen
def wall_without_an_answer(visit: Visit) -> None:
    page = visit.page
    page.route("**/api/art?*", lambda route: route.abort())
    page.goto("/", wait_until="domcontentloaded")
    page.get_by_role("alert").wait_for()


def _lose_connection(visit: Visit) -> None:
    visit.page.evaluate("loseConnection()")


@MESSAGES.screen
def artwall_not_reached(visit: Visit) -> None:
    page = _told(visit)
    wait_for_artwork(page)
    _lose_connection(visit)
    wall_notice(page).get_by_text("Artwall cannot be reached").wait_for()
    # The switch is still told, and what it tells takes the place of this.
    visit.again = lambda: _lose_connection(visit)


@MESSAGES.screen
def artwall_not_reached_in_the_menu(visit: Visit) -> None:
    artwall_not_reached(visit)
    open_menu(visit.page).get_by_text("Artwall cannot be reached").wait_for()


@MESSAGES.screen
def filters_not_loaded(visit: Visit) -> None:
    page = to_wall(visit)
    page.route("**/api/art/options*", lambda route: route.fulfill(status=500))
    page.reload(wait_until="domcontentloaded")
    wait_for_artwork(page)
    page.get_by_role("button", name="Filters").click()
    page.get_by_text("The filters could not be loaded.").wait_for()


@MESSAGES.screen
def search_not_saved(visit: Visit) -> None:
    page = to_wall(visit, "?tag=sea")
    page.route("**/api/saved-searches", lambda route: route.fulfill(status=500))
    open_filters(page)
    page.get_by_role("button", name="Save as collection").click()
    page.get_by_label("Collection name").fill("Evening light")
    page.get_by_role("button", name="Save", exact=True).click()
    page.get_by_text("It could not be saved.").wait_for()


@MESSAGES.screen
def artwork_not_found(visit: Visit) -> None:
    visit.page.goto("/artwork/sha256:none", wait_until="domcontentloaded")
    visit.page.get_by_role("alert").wait_for()


@MESSAGES.screen
def file_over_the_wall(visit: Visit) -> None:
    page = to_wall(visit)
    picture = visit.stage.art_root / "Coast" / "Cliffs.png"
    Drag(page, picture).move(*middle(page.get_by_role("main")))
    all_words(page).wait_for()


@MESSAGES.screen
def address_without_an_artwork(visit: Visit) -> None:
    visit.page.goto("/artwork/", wait_until="domcontentloaded")
    visit.page.get_by_text("This artwork could not be found").wait_for()


@MESSAGES.screen
def several_files_dropped(visit: Visit) -> None:
    page = to_wall(visit)
    coast = visit.stage.art_root / "Coast"
    drop(
        page,
        [coast / "Cliffs.png", coast / "Cliffs.json"],
        middle(page.get_by_role("main")),
    )
    wall_notice(page).wait_for()


@EMPTY.screen
def empty(visit: Visit) -> None:
    visit.page.goto("/", wait_until="domcontentloaded")
    visit.page.get_by_text("This wall is still empty").wait_for()


@EMPTY.screen
def first_scan(visit: Visit) -> None:
    page = _told(visit, status="scanning", scanned=1240)
    page.get_by_role("heading", name="Hanging your art").wait_for()


@EMPTY.screen
def art_arrives(visit: Visit) -> None:
    page = _told(visit, changing=True)
    page.get_by_role("heading", name="Your art is arriving").wait_for()


@EMPTY.screen
def first_scan_failed(visit: Visit) -> None:
    page = _told(visit, **FAILED)
    page.get_by_role("heading", name="Your art could not be scanned").wait_for()

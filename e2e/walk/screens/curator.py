"""The Curator's page, and its part of the menu."""

from __future__ import annotations

from typing import Any

from playwright.sync_api import Page

from pages.curate_again import curate_these, panel, translate_offer
from pages.curator_model import connect_seeing
from pages.curator_queue import chip, progress, telling
from pages.language import language_of
from pages.lookup_panel import use_sources
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.told import told
from walk.place import Place, Visit
from walk.screens.wall import to_wall
from walk.stages import stage

OF_THE_MODEL = ("fake-vl-8b", "fake-text-1b", "Museum")
CURATOR = Place("curator", stage, names=OF_THE_MODEL)


def connected(visit: Visit) -> Page:
    """Have the Curator know its model, and only the museum as its source."""
    page, around = visit.page, visit.stage
    if not page.request.get("/api/curator/model").json()["connected"]:
        connect_seeing(page, around.model, at_once=2)
        use_sources(page, around.museum, Museum="/search")
    return page


@CURATOR.screen
def page_without_a_model(visit: Visit) -> None:
    visit.page.goto("/curator", wait_until="domcontentloaded")
    visit.page.get_by_text("Connect a model", exact=True).wait_for()


def _busy_with(works: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return what the Curator tells about two works that it is at."""
    slow = told("source-slow", source="Rijksmuseum")
    not_searched = told("source-not-searched", source="Rijksmuseum", why=slow)
    steps = [
        {"told": told("details-read", title="Étretat"), "failed": False},
        {"told": not_searched, "failed": True},
        {
            "told": told(
                "artist-looked-through",
                works=20,
                artist="Claude Monet",
                source="Rijksmuseum",
            ),
            "failed": False,
        },
    ]
    comparing = told("comparing-with-artist", artist="Claude Monet")
    return [
        {
            "id": work["id"],
            "title": work["title"],
            "title_language": "und",
            "artist": work["artist"],
            "steps": steps,
            "doing": {"told": comparing, "done": 120, "of": 245},
            "minutes": 3,
        }
        for work in works
    ]


def _finished(work: dict[str, Any], status: str, *notes: Any) -> dict[str, Any]:
    return {
        "id": work["id"],
        "title": work["title"],
        "title_language": "und",
        "artist": work["artist"],
        "style": None,
        "status": status,
        "notes": None,
        "notes_language": None,
        "artwalls_notes": list(notes),
    }


def _telling(visit: Visit, state: str, **more: Any) -> Page:
    """Have the page hear that the Curator is in this state, with a large library."""
    page = connected(visit)
    works = page.request.get("/api/art").json()["items"]
    status = page.request.get("/api/curator/queue").json()
    gave_up = told("gave-up-after-time")
    counts = {
        "curated": 12_000,
        "unable-to-match": 2_920,
        "checked-by-you": 310,
        "waiting": 58_560,
    }
    told_now = {
        "state": state,
        "started": True,
        "done": 14_920,
        "of": 73_480,
        "counts": counts,
        "busy": _busy_with(works[:2]) if state in ("working", "pausing") else [],
        "finished": [
            _finished(works[2], "curated"),
            _finished(works[3], "unable-to-match", gave_up),
        ],
    }
    telling(page, {**status, **told_now, **more})
    return page


def shows_page(visit: Visit, state: str, **more: Any) -> None:
    """Open the Curator's page in this state."""
    page = _telling(visit, state, **more)
    page.goto("/curator", wait_until="domcontentloaded")
    progress(page).wait_for()


def shows_menu(visit: Visit, state: str, **more: Any) -> None:
    """Open the menu on the wall in this state."""
    page = _telling(visit, state, **more)
    page.goto("/", wait_until="domcontentloaded")
    wait_for_artwork(page)
    chip(page).wait_for()
    open_menu(page)


AT_WORK = {
    "seconds_left": 4 * 24 * 60 * 60,
    "seconds_a_work": 6,
    "wikiart": {"works": 12, "again_at": 1_800_000_000, "per_hour": 400},
    "web_spent_until": "2027-01-01",
}


@CURATOR.screen
def working(visit: Visit) -> None:
    shows_page(visit, "working", **AT_WORK)


@CURATOR.screen
def pausing(visit: Visit) -> None:
    shows_page(visit, "pausing")


@CURATOR.screen
def paused(visit: Visit) -> None:
    shows_page(visit, "paused")


@CURATOR.screen
def model_does_not_answer(visit: Visit) -> None:
    shows_page(visit, "lost", retry_in=60)


@CURATOR.screen
def done(visit: Visit) -> None:
    shows_page(visit, "done")


@CURATOR.screen
def not_started(visit: Visit) -> None:
    shows_page(visit, "not-started", started=False, done=0, more=1204, finished=[])


@CURATOR.screen
def menu_while_it_works(visit: Visit) -> None:
    shows_menu(visit, "working", **AT_WORK)


@CURATOR.screen
def menu_while_it_is_paused(visit: Visit) -> None:
    shows_menu(visit, "paused")


@CURATOR.screen
def menu_while_its_model_is_silent(visit: Visit) -> None:
    shows_menu(visit, "lost")


@CURATOR.screen
def curating_everything_again(visit: Visit) -> None:
    done(visit)
    visit.page.get_by_role("button", name="Curate again").click()
    panel(visit.page).wait_for()


@CURATOR.screen
def curating_a_selection(visit: Visit) -> None:
    connected(visit)
    page = to_wall(visit, "?artist=Paul+Signac")
    open_menu(page).get_by_role("button", name="Curate this work").click()
    panel(page).get_by_role("radio", name="All of it again").check()


def _untranslated(visit: Visit, works: int, search: str) -> None:
    """Open the panel for the works on the wall, of which so many lack something in the
    language of the page."""
    connected(visit)

    def show() -> None:
        told = {"language": language_of(visit.page) or "en", "works": works}
        visit.page.route(
            "**/api/translations/selection*", lambda route: route.fulfill(json=told)
        )
        page = to_wall(visit, search)
        curate_these(open_menu(page)).click()
        translate_offer(page).wait_for()

    visit.again = show
    show()


@CURATOR.screen
def curating_works_of_which_some_are_not_translated(visit: Visit) -> None:
    _untranslated(visit, 905, "?kind=art")


@CURATOR.screen
def curating_one_work_that_is_not_translated(visit: Visit) -> None:
    _untranslated(visit, 1, "?artist=Paul+Signac")

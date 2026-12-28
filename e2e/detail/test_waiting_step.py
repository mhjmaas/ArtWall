"""Browser coverage for going on to the next artwork while the wall still has a work as it
was before the user changed it."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import Browser, Page, Route, expect

from pages.detail import position_of, step_button
from pages.edit_form import button, open_form, text
from pages.wall import artwork_link
from support.numbered_walls import numbered_wall, wait_for_detail
from support.waiting import next_frames, wait_until

DESKTOP = {"width": 1440, "height": 900}
WALL = "**/api/art?*"
RANDOM = "**/api/art/random?*"


@contextmanager
def waiting_next(
    browser: Browser, tmp_path: Path, clock: bool = False
) -> Iterator[tuple[Page, list[Route]]]:
    """Save Piece 001, which then leaves the wall, and press Previous and Next while the
    wall is still to load again. Returns the page at Piece 000, and those requests."""
    with numbered_wall(browser, tmp_path, 6, viewport=DESKTOP) as page:
        if clock:
            page.clock.install()
        page.goto("/?status=not-curated")
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")
        wall: list[Route] = []
        page.route(WALL, wall.append)
        open_form(page)
        text(page, "Title").fill("Seen 001")
        button(page, "Save details").click()
        wait_for_detail(page, "Seen 001")
        expect(page.get_by_text("Details saved.")).to_be_visible()
        step_button(page, "previous").click()
        wait_for_detail(page, "Piece 000")
        wait_until(page, lambda: len(wall) > 0, "the wall to load again")
        step_button(page, "next").click()
        next_frames(page)
        yield page, wall


def test_next_waits_for_the_wall_and_says_so(browser: Browser, tmp_path: Path) -> None:
    with waiting_next(browser, tmp_path) as (page, wall):
        wait_for_detail(page, "Piece 000")
        expect(step_button(page, "next")).to_have_attribute("aria-busy", "true")
        expect(step_button(page, "previous")).not_to_have_attribute("aria-busy", "true")
        expect(page.get_by_text("Waiting for the wall…")).to_have_role("status")

        wall[-1].continue_()

        wait_for_detail(page, "Piece 002")
        expect(step_button(page, "next")).not_to_have_attribute("aria-busy", "true")
        expect(page.get_by_text("Waiting for the wall…")).to_have_count(0)


def test_next_goes_on_when_the_wall_could_not_load(
    browser: Browser, tmp_path: Path
) -> None:
    """Without an answer, the wall as it was is the best there is."""
    with waiting_next(browser, tmp_path) as (page, wall):
        wall[-1].abort()
        wait_for_detail(page, "Seen 001")


def test_next_does_not_wait_for_ever(browser: Browser, tmp_path: Path) -> None:
    with waiting_next(browser, tmp_path, clock=True) as (page, _):
        page.clock.run_for(4_000)
        wait_for_detail(page, "Piece 000")
        page.clock.run_for(1_500)
        wait_for_detail(page, "Seen 001")


def test_another_work_that_opens_meanwhile_ends_the_wait(
    browser: Browser, tmp_path: Path
) -> None:
    chosen: list[str] = []

    def not_the_last(route: Route) -> None:
        # The last one has no next work, which would hide a step that still goes on.
        answer = route.fetch()
        while answer.json()["artwork"]["title"] == "Piece 005":
            answer = route.fetch()
        chosen.append(answer.json()["artwork"]["title"])
        route.fulfill(response=answer)

    with waiting_next(browser, tmp_path) as (page, wall):
        page.route(RANDOM, not_the_last)
        page.get_by_role("button", name="Random work").click()
        heading = page.get_by_role("heading", level=1)
        expect(heading).not_to_have_text("Piece 000")
        next_frames(page, 5)
        expect(heading).to_have_text(chosen[0])

        wall[-1].continue_()

        # The place tells that the wall has loaded without the saved work.
        expect(position_of(page)).to_contain_text(" of 5")
        next_frames(page, 5)
        expect(heading).to_have_text(chosen[0])


def test_the_form_that_opens_meanwhile_ends_the_wait(
    browser: Browser, tmp_path: Path
) -> None:
    with waiting_next(browser, tmp_path) as (page, wall):
        open_form(page)
        text(page, "Title").fill("Typed meanwhile")
        wall[-1].continue_()
        next_frames(page, 5)
        expect(text(page, "Title")).to_have_value("Typed meanwhile")
        button(page, "Cancel").click()
        button(page, "Discard").click()
        next_frames(page, 5)
        wait_for_detail(page, "Piece 000")


def test_next_waits_after_a_favorite_that_was_taken_off(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 3, viewport=DESKTOP) as page:
        for work in page.request.get("/api/art").json()["items"]:
            put = page.request.put(
                f"/api/art/{quote(work['id'], safe='')}/favorite",
                data={"favorite": True},
            )
            assert put.ok, put.text()
        page.goto("/?favorite=true")
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")
        wall: list[Route] = []
        page.route(WALL, wall.append)
        page.get_by_role("button", name="Favorited").click()
        wait_until(page, lambda: len(wall) > 0, "the wall to load again")
        step_button(page, "previous").click()
        wait_for_detail(page, "Piece 000")
        step_button(page, "next").click()
        next_frames(page)
        wait_for_detail(page, "Piece 000")
        wall[-1].continue_()
        wait_for_detail(page, "Piece 002")

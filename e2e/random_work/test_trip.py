"""Browser coverage for the trip along the wall to a random work."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link
from pages.wall_menu import menu, open_menu
from support.addresses import plain
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.numbered_walls import numbered_wall, piece_id, wait_for_detail
from support.waiting import next_frames

RANDOM = "**/api/art/random?*"
# The browser fixture leaves out motion, and these tests are about it.
MOVING = {"viewport": DESKTOP, "reduced_motion": "no-preference"}

# How far along the wall the screen is. The wall is not scrolled on the way: the browser
# moves what hangs on it.
WALL_X = """() => {
    const hung = document.querySelector('.wall-scroller [data-place]')?.parentElement;
    return hung ? -hung.getBoundingClientRect().left : null;
}"""

# Notes where the wall was and which way it zoomed, until the trip is over.
WATCH_TRIP = """() => {
    const wallX = WALL_X;
    const root = document.documentElement;
    const seen = { zooms: [], places: [], path: null };
    window.tripSeen = new Promise((resolve) => {
        let started = false;
        const look = () => {
            const travelling = root.dataset.trip !== undefined;
            started ||= travelling;
            const zoom = root.dataset.zoom;
            if (zoom && seen.zooms.at(-1) !== zoom) {
                seen.zooms.push(zoom);
            }
            const x = wallX();
            if (travelling && x !== null) {
                seen.places.push(Math.round(x));
                seen.path ??= location.pathname;
            }
            if (started && !travelling) {
                resolve(seen);
            } else {
                requestAnimationFrame(look);
            }
        };
        look();
    });
}""".replace("WALL_X", WALL_X)

# Does something in the page as soon as the wall glides, however slow the test is.
WHEN_GLIDING = """(act) => {
    const wallX = WALL_X;
    const root = document.documentElement;
    window.acted = new Promise((resolve) => {
        let first = null;
        const look = () => {
            const x = wallX();
            if (root.dataset.trip !== undefined && x !== null) {
                first ??= x;
                if (Math.abs(x - first) > 5) {
                    if (act === 'back') {
                        history.back();
                    } else if (act === 'press') {
                        document.body.dispatchEvent(
                            new PointerEvent('pointerdown', { bubbles: true }));
                    } else {
                        document.body.dispatchEvent(
                            new KeyboardEvent('keydown', { key: act, bubbles: true }));
                    }
                    resolve();
                    return;
                }
            }
            requestAnimationFrame(look);
        };
        look();
    });
}""".replace("WALL_X", WALL_X)

# Notes each time that the wall breaks on the way: when no artwork stays on the screen
# from one frame to the next, or when those that stay do not all move by the same.
WATCH_BREAKS = """() => {
    const root = document.documentElement;
    const seen = { breaks: [], positions: new Set(), frames: 0 };
    window.breaksSeen = new Promise((resolve) => {
        let before = null;
        let last = 0;
        const look = (now) => {
            const gliding = root.dataset.trip !== undefined && !root.dataset.zoom;
            const places = new Map();
            for (const place of document.querySelectorAll('#wall [data-place]')) {
                const { left, right } = place.getBoundingClientRect();
                if (right > 0 && left < innerWidth) {
                    places.set(place.dataset.place, left);
                    seen.positions.add(Number(place.dataset.place));
                }
            }
            // A slow computer may miss frames, and then much may have passed.
            if (gliding && before && now - last < 60) {
                const moves = [...places].filter(([key]) => before.has(key))
                    .map(([key, left]) => left - before.get(key));
                const same = Math.max(...moves) - Math.min(...moves) < 1;
                if (moves.length === 0 || !same) {
                    seen.breaks.push([[...before.keys()], [...places.keys()]]);
                }
                seen.frames += 1;
            }
            if (before && root.dataset.trip === undefined) {
                resolve({ ...seen, positions: [...seen.positions] });
                return;
            }
            before = gliding ? places : before;
            last = now;
            requestAnimationFrame(look);
        };
        requestAnimationFrame(look);
    });
}"""

ON_SCREEN = """(title) => {
    const link = [...document.querySelectorAll('#wall [data-artwork-id]')]
        .find((link) => link.ariaLabel.startsWith(`${title},`));
    const box = link?.getBoundingClientRect();
    return Boolean(box) && box.left >= 0 && box.right <= window.innerWidth;
}"""


def choose(page: Page, position: int, filters: str = "") -> None:
    """Let the server's next choices be the artwork at a position of the wall."""
    url = f"/api/art?offset={position}&limit=1{filters}"
    artwork = page.request.get(url).json()["items"][0]
    page.route(
        RANDOM,
        lambda route: route.fulfill(json={"artwork": artwork, "position": position}),
    )


def reload_wall(page: Page) -> None:
    """Start again, so that the next work is one that the test chose."""
    with page.expect_response(RANDOM):
        page.reload()
    artwork_link(page, "Piece 000").wait_for()


def press_random(page: Page) -> None:
    page.get_by_role("button", name="Random work").click()


def end_trip(page: Page) -> None:
    """Wait until the trip is over, and nothing moves."""
    page.wait_for_function(
        """() => {
            const { trip, zoom } = document.documentElement.dataset;
            return trip === undefined && zoom === undefined;
        }"""
    )


def open_first(page: Page) -> None:
    """Open the first artwork, with the next random work known."""
    with page.expect_response(RANDOM):
        artwork_link(page, "Piece 000").click()
    wait_for_detail(page, "Piece 000")
    page.wait_for_function("document.documentElement.dataset.zoom === undefined")
    next_frames(page)


def test_from_the_wall_it_glides_and_zooms_in(browser: Browser, tmp_path: Path) -> None:
    """The wall speeds along to a work far away, which closes to its own place."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        reload_wall(page)
        entries = page.evaluate("history.length")
        page.evaluate(WATCH_TRIP)
        press_random(page)
        seen = page.evaluate("window.tripSeen")
        wait_for_detail(page, "Piece 200")
        assert seen["zooms"] == ["in"]
        # On the way it is still the wall.
        assert seen["path"] == "/"
        places = seen["places"]
        assert places == sorted(places) and len(set(places)) > 3
        assert page.evaluate("history.length") == entries + 1

        page.go_back()
        artwork_link(page, "Piece 200").wait_for()
        assert page.evaluate(ON_SCREEN, "Piece 200")


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
@pytest.mark.parametrize(("start", "end"), [(0, 230), (259, 20)])
def test_a_long_way_goes_by_as_one_wall(
    browser: Browser, tmp_path: Path, start: int, end: int, screen: dict[str, int]
) -> None:
    """Most of the way is left out, and nobody sees where, in either direction."""
    options = {**MOVING, "viewport": screen}
    with numbered_wall(browser, tmp_path, 260, **options) as page:
        choose(page, end)
        reload_wall(page)
        if start:
            page.keyboard.press("End")
            artwork_link(page, f"Piece {start}").wait_for()
            next_frames(page)
        page.evaluate(WATCH_BREAKS)
        if screen == PHONE:
            open_menu(page).get_by_role("button", name="Open a random work").click()
        else:
            press_random(page)
        seen = page.evaluate("window.breaksSeen")
        wait_for_detail(page, f"Piece {end:03d}")
        assert seen["frames"] > 5
        assert seen["breaks"] == []
        assert {start, end} <= set(seen["positions"])
        assert len(seen["positions"]) < 130


def test_from_an_artwork_it_zooms_out_first(browser: Browser, tmp_path: Path) -> None:
    """The next work takes the place of the one before, also for the keyboard."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        reload_wall(page)
        open_first(page)
        entries = page.evaluate("history.length")
        page.evaluate(WATCH_TRIP)
        button = page.get_by_role("button", name="Random work")
        button.focus()
        page.keyboard.press("Enter")
        seen = page.evaluate("window.tripSeen")
        wait_for_detail(page, "Piece 200")
        assert seen["zooms"] == ["out", "in"]
        assert plain(seen["path"]) == f"/artwork/{piece_id(tmp_path, 200)}"
        assert len(set(seen["places"])) > 3
        assert page.evaluate("history.length") == entries
        expect(button).to_be_focused()
        status = page.get_by_role("main").get_by_role("status").first
        expect(status).to_have_text("Piece 200, artist unknown, 201 of 260")

        page.keyboard.press("Escape")
        artwork_link(page, "Piece 200").wait_for()
        end_trip(page)
        assert page.evaluate(ON_SCREEN, "Piece 200")
        assert page.evaluate("location.pathname") == "/"


def test_a_work_on_the_screen_needs_no_gliding(
    browser: Browser, tmp_path: Path
) -> None:
    """Then only the zoom moves."""
    with numbered_wall(browser, tmp_path, 40, **MOVING) as page:
        choose(page, 2)
        reload_wall(page)
        page.evaluate(WATCH_TRIP)
        press_random(page)
        seen = page.evaluate("window.tripSeen")
        wait_for_detail(page, "Piece 002")
        assert seen["zooms"] == ["in"]
        assert len(set(seen["places"])) == 1


@pytest.mark.parametrize("skip", ["press", "Escape", "Enter"])
@pytest.mark.parametrize("from_artwork", [False, True])
def test_any_press_on_the_way_goes_straight_to_the_work(
    browser: Browser, tmp_path: Path, skip: str, from_artwork: bool
) -> None:
    """The rest of the trip is left out, and nothing else is pressed."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        reload_wall(page)
        if from_artwork:
            open_first(page)
        page.evaluate(WATCH_TRIP)
        page.evaluate(WHEN_GLIDING, skip)
        press_random(page)
        page.evaluate("window.acted")
        wait_for_detail(page, "Piece 200")
        seen = page.evaluate("window.tripSeen")
        assert "in" not in seen["zooms"]
        end_trip(page)
        assert page.evaluate("location.pathname").startswith("/artwork/")

        page.go_back()
        artwork_link(page, "Piece 200").wait_for()
        end_trip(page)
        assert page.evaluate(ON_SCREEN, "Piece 200")


def test_back_on_the_way_stays_on_the_wall(browser: Browser, tmp_path: Path) -> None:
    """The work does not open any more, and the wall can be used where it is."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        reload_wall(page)
        open_first(page)
        page.evaluate(WHEN_GLIDING, "back")
        press_random(page)
        page.evaluate("window.acted")
        page.wait_for_url("**/")
        end_trip(page)
        expect(page.locator("#artwork-detail")).to_have_count(0)
        expect(page.locator("[inert]")).to_have_count(0)
        page.keyboard.press("Home")
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")

        page.go_forward()
        wait_for_detail(page, "Piece 001")


def test_back_before_the_zoom_starts_leaves_for_the_wall(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall is not left waiting for a trip that never comes to its end."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        reload_wall(page)
        open_first(page)
        # The browser takes a moment to start the zoom, and gets Back in it.
        page.evaluate(
            """() => {
                const start = document.startViewTransition.bind(document);
                document.startViewTransition = (change) => {
                    document.startViewTransition = start;
                    return start(async () => {
                        const left = new Promise((resolve) =>
                            addEventListener('popstate', resolve, { once: true }));
                        history.back();
                        await left;
                        return change();
                    });
                };
            }"""
        )
        press_random(page)
        page.wait_for_url("**/")
        end_trip(page)
        expect(page.locator("[inert]")).to_have_count(0)
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")


def test_the_trip_goes_along_the_matches(browser: Browser, tmp_path: Path) -> None:
    """With a search on, the wall that it passes has only what matches."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 90, "&q=piece_1")
        with page.expect_response(RANDOM):
            page.goto("/?q=piece_1")
        artwork_link(page, "Piece 100").wait_for()
        press_random(page)
        wait_for_detail(page, "Piece 190")
        end_trip(page)
        expect(page.locator(".detail-position")).to_have_text("91 of 100")
        page.go_back()
        artwork_link(page, "Piece 190").wait_for()
        assert page.evaluate(ON_SCREEN, "Piece 190")
        assert page.url.endswith("/?q=piece_1")


def test_an_artwork_outside_the_matches_has_no_way(
    browser: Browser, tmp_path: Path
) -> None:
    """It does not hang on this wall, so the random work comes at once."""
    with numbered_wall(browser, tmp_path, 130, **MOVING) as page:
        choose(page, 20, "&q=piece_1")
        with page.expect_response(RANDOM):
            page.goto(f"/artwork/{piece_id(tmp_path, 5)}?q=piece_1")
        wait_for_detail(page, "Piece 005")
        next_frames(page)
        press_random(page)
        wait_for_detail(page, "Piece 120")
        assert page.evaluate("document.documentElement.dataset.trip === undefined")


def test_what_cannot_load_ahead_is_not_reported(
    browser: Browser, tmp_path: Path
) -> None:
    """Nobody asked for that part of the wall yet, and the work opens all the same."""
    # The batches around the work. Each starts at its offset while the one before it
    # has not loaded.
    ahead = re.compile(r"/api/art\?.*offset=(144|192)")
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        page.route(ahead, lambda route: route.abort())
        with page.expect_event(
            "requestfailed", lambda request: ahead.search(request.url) is not None
        ):
            page.reload()
        artwork_link(page, "Piece 000").wait_for()
        next_frames(page)
        expect(page.get_by_role("alert")).to_have_count(0)
        press_random(page)
        wait_for_detail(page, "Piece 200")


def test_a_trip_from_the_menu_closes_it(browser: Browser, tmp_path: Path) -> None:
    """On a phone the button is in the menu, which would cover the wall."""
    options = {**MOVING, "viewport": PHONE}
    with numbered_wall(browser, tmp_path, 60, **options) as page:
        choose(page, 50)
        reload_wall(page)
        open_menu(page).get_by_role("button", name="Open a random work").click()
        expect(menu(page)).to_have_count(0)
        wait_for_detail(page, "Piece 050")
        end_trip(page)
        page.go_back()
        artwork_link(page, "Piece 050").wait_for()
        assert page.evaluate(ON_SCREEN, "Piece 050")

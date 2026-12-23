"""Browser coverage for how the wall glides on a trip: the browser moves it by itself,
and it ends up where it belongs, wherever the glide ends."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link
from support.folder_walls import DESKTOP
from support.numbered_walls import fake_catalog, numbered_wall, wait_for_detail
from support.waiting import next_frames

RANDOM = "**/api/art/random?*"
# The browser fixture leaves out motion, and these tests are about it.
MOVING = {"viewport": DESKTOP, "reduced_motion": "no-preference"}

# Notes at every frame of a glide where the artworks on the screen are, how each lies on
# the plaster, where the light is, what moves the wall, how far it is scrolled, and where
# the map's marker is. Then the first frame after the glide, or null when the wall is
# gone by then.
WATCH_GLIDE = """() => {
    const TILE = 512;
    const root = document.documentElement;
    const frame = () => {
        const scroller = document.querySelector('.wall-scroller');
        const hung = scroller?.querySelector('[data-place]')?.parentElement;
        if (!hung) {
            return null;
        }
        const plaster = [...scroller.querySelectorAll('.wall-run, .wall-run *')].find(
            (part) => getComputedStyle(part).backgroundImage.includes('plaster'));
        const tile = plaster.getBoundingClientRect().left +
            parseFloat(getComputedStyle(plaster).backgroundPositionX);
        const places = {};
        const phases = {};
        for (const place of scroller.querySelectorAll('[data-place]')) {
            const { left, right } = place.getBoundingClientRect();
            if (right > 0 && left < innerWidth) {
                places[place.dataset.place] = left;
                phases[place.dataset.place] = (((left - tile) % TILE) + TILE) % TILE;
            }
        }
        return {
            places,
            phases,
            light: scroller.querySelector('.wall-run-light').getBoundingClientRect().left,
            x: -hung.getBoundingClientRect().left,
            zooms: root.dataset.zoom !== undefined,
            scrolled: scroller.scrollLeft,
            motions: hung.getAnimations().map((motion) => motion.playState),
            marked: Number(document.querySelector('.wall-map input')?.value),
        };
    };
    window.glide = { frames: [], after: null, over: false };
    const look = () => {
        const now = frame();
        if (now?.motions.length) {
            window.glide.frames.push(now);
        } else if (window.glide.frames.length > 0) {
            window.glide.after = now;
            window.glide.over = true;
            return;
        }
        requestAnimationFrame(look);
    };
    look();
}"""
OVER = "() => window.glide.over"
# The wall has gone more than half of the way, and is still fast.
UNDER_WAY = """() => {
    const hung = document.querySelector('.wall-scroller [data-place]')?.parentElement;
    const [motion] = hung?.getAnimations() ?? [];
    return motion?.effect.getComputedTiming().progress > 0.55;
}"""


def choose(page: Page, position: int) -> None:
    """Let the server's next choices be the artwork at a position of the wall."""
    works = page.request.get(f"/api/art?offset={position}&limit=1").json()["items"]
    page.route(
        RANDOM,
        lambda route: route.fulfill(json={"artwork": works[0], "position": position}),
    )


def start_glide(page: Page, position: int) -> None:
    """Start on the trip to an artwork, with everything about the glide noted."""
    choose(page, position)
    with page.expect_response(RANDOM):
        page.reload()
    artwork_link(page, "Piece 000").wait_for()
    page.evaluate(WATCH_GLIDE)
    page.get_by_role("button", name="Random work").click()


def end_trip(page: Page) -> None:
    page.wait_for_function(
        """() => {
            const { trip, zoom } = document.documentElement.dataset;
            return trip === undefined && zoom === undefined;
        }"""
    )


def expect_still_light(frames: list[dict[str, Any]]) -> None:
    """The light stays where it is in the room, whatever goes by."""
    assert [frame["light"] for frame in frames] == pytest.approx(
        [0] * len(frames), abs=0.5
    )


def expect_one_wall(frames: list[dict[str, Any]]) -> None:
    """Every artwork hangs on the same spot of the plaster, from first to last."""
    first: dict[str, float] = {}
    for frame in frames:
        for place, phase in frame["phases"].items():
            away = abs(phase - first.setdefault(place, phase))
            assert min(away, 512 - away) < 1
    assert len(first) > 5


def in_the_middle(places: dict[str, float]) -> str:
    return min(places, key=lambda place: abs(places[place] - DESKTOP["width"] / 2))


@pytest.mark.parametrize("position", [30, 200])
def test_the_browser_moves_the_wall_and_not_the_light(
    browser: Browser, tmp_path: Path, position: int
) -> None:
    """On a short way, and on a long one of which the middle is left out. The wall stays
    as it is at the end, until the artwork has opened."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        start_glide(page, position)
        page.wait_for_function(OVER)
        glide = page.evaluate("window.glide")
        frames = glide["frames"]
        assert len(frames) > 5
        assert {frame["scrolled"] for frame in frames} == {0}
        states = {state for frame in frames for state in frame["motions"]}
        assert states <= {"running", "finished"}
        assert glide["after"] is None
        expect_still_light(frames)
        expect_one_wall(frames)

        assert in_the_middle(frames[-1]["places"]) in {
            str(near) for near in range(position - 4, position + 5)
        }
        assert str(position) in frames[-1]["places"]
        marks = [frame["marked"] for frame in frames if frame["motions"] == ["running"]]
        assert marks == sorted(marks)
        assert len(set(marks)) > 3
        wait_for_detail(page, f"Piece {position:03d}")


def test_the_page_starts_a_glide_that_begins_during_the_zoom(
    browser: Browser, tmp_path: Path
) -> None:
    """The browser takes over once nothing zooms, and the wall never goes back."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        with page.expect_response(RANDOM):
            page.reload()
        with page.expect_response(RANDOM):
            artwork_link(page, "Piece 000").click()
        wait_for_detail(page, "Piece 000")
        end_trip(page)
        next_frames(page)

        page.evaluate(WATCH_GLIDE)
        page.get_by_role("button", name="Random work").click()
        page.wait_for_function(OVER)
        frames = page.evaluate("window.glide.frames")
        assert frames[0]["zooms"]
        states = [frame["motions"][0] for frame in frames]
        started = states.index("running")
        assert set(states[:started]) == {"paused"}
        assert "paused" not in states[started:]
        assert not any(frame["zooms"] for frame in frames[started:])
        places = [frame["x"] for frame in frames]
        assert places == sorted(places)
        expect_still_light(frames)
        expect_one_wall(frames)
        wait_for_detail(page, "Piece 200")


def test_a_glide_that_is_stopped_leaves_the_wall_where_it_is(
    browser: Browser, tmp_path: Path
) -> None:
    """Going back keeps what is on the screen then, also after reloading."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        choose(page, 200)
        with page.expect_response(RANDOM):
            page.reload()
        with page.expect_response(RANDOM):
            artwork_link(page, "Piece 000").click()
        wait_for_detail(page, "Piece 000")
        end_trip(page)
        next_frames(page)

        page.evaluate(WATCH_GLIDE)
        page.get_by_role("button", name="Random work").click()
        page.wait_for_function(UNDER_WAY)
        page.evaluate("history.back()")
        page.wait_for_function(OVER)
        end_trip(page)
        expect(page.locator("#artwork-detail")).to_have_count(0)
        glide = page.evaluate("window.glide")
        before, after = glide["frames"][-1]["places"], glide["after"]["places"]
        # All of it goes on by the same little, as from one frame to the next. What was
        # on the smaller of the two parts of the way is gone.
        moves = [
            left - before[place] for place, left in after.items() if place in before
        ]
        assert len(moves) > 3
        assert max(moves) - min(moves) < 1
        assert max(abs(move) for move in moves) < 400

        # The arriving part hangs elsewhere on the wall now, and the plaster with it.
        expect_still_light([*glide["frames"], glide["after"]])
        expect_one_wall([*glide["frames"], glide["after"]])

        middle = in_the_middle(after)
        rested = page.locator(f'#wall [data-place="{middle}"]')
        left = rested.evaluate("(link) => link.getBoundingClientRect().left")
        assert left == pytest.approx(after[middle], abs=1)
        # The address is written once the wall rests.
        page.wait_for_function("history.state?.anchor?.position > 0")
        page.reload()
        rested.wait_for()
        assert rested.evaluate(
            "(link) => link.getBoundingClientRect().left"
        ) == pytest.approx(left, abs=2)


def test_the_plaster_stays_behind_the_art_on_a_very_long_wall(
    browser: Browser, tmp_path: Path
) -> None:
    """There the wall also slides along behind what scrolls when it comes to rest."""
    with numbered_wall(browser, tmp_path, 1, **MOVING) as page:
        fake_catalog(page, [("", 200_000)])
        page.route("**/api/art/thumbnail?*", lambda route: route.abort())
        artwork = {**page.request.get("/api/art").json()["items"][0], "id": "150000"}
        choice = {"artwork": artwork, "position": 150_000}
        page.route(RANDOM, lambda route: route.fulfill(json=choice))
        with page.expect_response(RANDOM):
            page.reload()
        artwork_link(page, "Work 0").wait_for()
        page.evaluate(WATCH_GLIDE)
        page.get_by_role("button", name="Random work").click()
        page.wait_for_function(UNDER_WAY)
        # As when going back to an entry of the same wall.
        page.evaluate("dispatchEvent(new PopStateEvent('popstate'))")
        page.wait_for_function(OVER)
        glide = page.evaluate("window.glide")
        # So the run starts elsewhere on the wall, which is further than it is wide.
        width = page.evaluate("document.querySelector('.wall-run').offsetWidth")
        assert min(int(place) for place in glide["after"]["places"]) > 100_000
        assert glide["after"]["scrolled"] < width
        expect_still_light([*glide["frames"], glide["after"]])
        expect_one_wall([*glide["frames"], glide["after"]])


def test_a_window_that_changes_on_the_way_still_arrives(
    browser: Browser, tmp_path: Path
) -> None:
    """Everything hangs elsewhere then, also the work that it goes to."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        start_glide(page, 200)
        page.wait_for_function(UNDER_WAY)
        page.set_viewport_size({"width": 1000, "height": 700})
        wait_for_detail(page, "Piece 200")
        end_trip(page)
        page.go_back()
        link = artwork_link(page, "Piece 200")
        link.wait_for()
        end_trip(page)
        expect(link).to_be_in_viewport(ratio=1)
        expect(page.locator("[inert]")).to_have_count(0)

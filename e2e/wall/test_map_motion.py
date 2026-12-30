"""Browser coverage for how the map moves the wall: it glides to where it is pressed, and
goes after a drag."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link
from support.folder_walls import DESKTOP, open_folders, slider
from support.numbered_walls import numbered_wall

# The browser fixture leaves out motion, and these tests are about it.
MOVING = {"viewport": DESKTOP, "reduced_motion": "no-preference"}
# Notes at every frame where the wall is, also while a glide moves it over its scroll, and
# how far along the map the marker is.
WATCH = """() => {
    window.seen = [];
    const look = () => {
        const art = document.querySelector('.wall-run-art');
        const { m41 } = new DOMMatrix(getComputedStyle(art).transform);
        window.seen.push([
            document.querySelector('.wall-scroller').scrollLeft - m41,
            parseFloat(document.querySelector('.wall-map-marker').style.left),
            art.getAnimations().length,
        ]);
        requestAnimationFrame(look);
    };
    look();
}"""
GLIDES = "window.seen.at(-1)[2] > 0"
RESTS = """() => {
    const last = window.seen.slice(-12).map(([x]) => x);
    return last.length === 12 && Math.max(...last) - Math.min(...last) < 0.5
        && document.querySelector('[inert]') === null;
}"""


def on_map(page: Page, share: float) -> tuple[float, float]:
    """Return a point on the map, by its share of the way."""
    box = page.locator(".wall-map-strip").bounding_box()
    assert box is not None
    return box["x"] + box["width"] * share, box["y"] + box["height"] / 2


def places(page: Page) -> list[float]:
    """Return where the wall was at every frame."""
    found: list[float] = page.evaluate("window.seen.map(([x]) => x)")
    return found


@pytest.mark.parametrize("share", [0.1, 0.8], ids=["near", "far"])
def test_a_press_on_the_map_glides_there(
    browser: Browser, tmp_path: Path, share: float
) -> None:
    """All the way, or without the middle of a long way. The marker goes along."""
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        page.evaluate(WATCH)
        page.mouse.click(*on_map(page, share))
        page.wait_for_function(GLIDES)
        page.wait_for_function(RESTS)
        there = int(slider(page).input_value())
        assert there == pytest.approx(share * 260, abs=1)
        expect(artwork_link(page, f"Piece {there - 1:03d}")).to_be_in_viewport()
        marked = page.evaluate("window.seen.map(([, marker]) => marker)")
        assert marked == sorted(marked)
        assert len(set(marked)) > 5


def test_another_press_on_the_way_glides_on_from_there(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        page.evaluate(WATCH)
        page.mouse.click(*on_map(page, 0.8))
        page.wait_for_function(GLIDES)
        page.mouse.click(*on_map(page, 0.3))
        page.wait_for_function(RESTS)
        expect(artwork_link(page, "Piece 077")).to_be_in_viewport()
        # The wall can be used again.
        artwork_link(page, "Piece 077").click()
        expect(page.get_by_role("heading", level=1, name="Piece 077")).to_be_visible()


def test_a_press_on_the_wall_goes_there_at_once(
    browser: Browser, tmp_path: Path
) -> None:
    with numbered_wall(browser, tmp_path, 260, **MOVING) as page:
        page.evaluate(WATCH)
        page.mouse.click(*on_map(page, 0.8))
        page.wait_for_function(GLIDES)
        page.mouse.click(700, 400)
        page.wait_for_function(f"!({GLIDES})")
        expect(artwork_link(page, "Piece 207")).to_be_in_viewport()
        assert page.evaluate("location.pathname") == "/"


def test_the_wall_goes_after_a_drag_and_never_turns_back(
    browser: Browser, tmp_path: Path
) -> None:
    """Artworks hang above each other, so the next one can be further back."""
    with numbered_wall(browser, tmp_path, 120, **MOVING) as page:
        x, y = on_map(page, 0)
        end, _ = on_map(page, 0.7)
        page.mouse.move(x, y)
        page.mouse.down()
        page.evaluate(WATCH)
        for step in range(60):
            page.mouse.move(x + (end - x) * (step + 1) / 60, y)
            page.evaluate("new Promise(requestAnimationFrame)")
        # The marker is where the hand is, and the wall not yet.
        assert int(slider(page).input_value()) == pytest.approx(84, abs=1)
        page.mouse.up()
        page.wait_for_function(RESTS)
        seen = places(page)
        assert seen == sorted(seen)
        assert len(set(seen)) > 40
        # It comes to a gentle stop.
        steps = [after - before for before, after in pairwise(seen)]
        moving = [step for step in steps if step > 0]
        assert max(moving[-5:]) < max(moving) / 5
        expect(slider(page)).to_have_value("84")
        expect(artwork_link(page, "Piece 083")).to_be_in_viewport()


def test_a_wheel_after_the_drag_takes_over(browser: Browser, tmp_path: Path) -> None:
    with numbered_wall(browser, tmp_path, 120, **MOVING) as page:
        page.mouse.move(*on_map(page, 0))
        page.mouse.down()
        page.mouse.move(*on_map(page, 0.5), steps=5)
        page.mouse.up()
        page.locator("#wall").hover()
        page.mouse.wheel(0, -1500)
        page.evaluate(WATCH)
        page.wait_for_function(RESTS)
        # The map tells where the wall is again.
        page.keyboard.press("Home")
        expect(slider(page)).to_have_value("1")


def test_hovering_the_map_animates_the_section_words(
    browser: Browser, tmp_path: Path
) -> None:
    """The section name fades in without animating the position."""
    with open_folders(browser, tmp_path, {"A": 100, "B": 100}) as page:
        page.emulate_media(reduced_motion="no-preference")
        name = page.locator(".wall-map-name")
        position = page.locator(".wall-map-position")
        page.mouse.move(*on_map(page, 0.75))
        expect(name).to_have_text("B")
        assert (
            name.evaluate("one => getComputedStyle(one).animationName")
            == "wall-map-words-come"
        )
        assert (
            position.evaluate("one => getComputedStyle(one).animationName") == "none"
        )

        page.emulate_media(reduced_motion="reduce")
        assert (
            name.evaluate("one => getComputedStyle(one).animationName") == "none"
        )


def test_reduced_motion_goes_there_at_once(browser: Browser, tmp_path: Path) -> None:
    with numbered_wall(browser, tmp_path, 120, viewport=DESKTOP) as page:
        page.evaluate(WATCH)
        page.mouse.click(*on_map(page, 0.8))
        expect(artwork_link(page, "Piece 095")).to_be_in_viewport()
        assert len(set(places(page))) <= 2

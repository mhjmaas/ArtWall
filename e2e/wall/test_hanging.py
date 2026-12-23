"""Browser coverage for how artwork hangs and how the wall moves on every screen."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page

from pages.wall import artwork_link, wait_for_artwork
from support.files import make_image
from support.server import running_server
from support.waiting import next_frames

DESKTOP = {"width": 1440, "height": 900}
TABLET = {"width": 820, "height": 1180}
PHONE = {"width": 390, "height": 844}
SCREENS = pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])

SCROLL_LEFT = "document.querySelector('.wall-scroller').scrollLeft"
PLACES = """() => [...document.querySelectorAll('#wall [data-artwork-id]')].map((link) => {
    const box = link.getBoundingClientRect();
    return [box.left, box.top, box.right, box.bottom];
})"""


@contextmanager
def open_wall(
    browser: Browser, tmp_path: Path, screen: dict[str, int], count: int = 130
) -> Iterator[Page]:
    """Open a wall of numbered artworks, "Piece 000" and on."""
    for index in range(count):
        make_image(tmp_path / "art" / f"Piece_{index:03d}.png", (index, 40, 60))
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=screen, reduced_motion="reduce"
        )
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def resize(page: Page, screen: dict[str, int]) -> None:
    """Resize the window and wait until the artwork hangs for that size."""
    page.set_viewport_size(screen)
    page.wait_for_function(
        """(width) => document.querySelector('.wall-scroller').clientWidth === width &&
            new Promise((resolve) =>
                requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))))""",
        arg=screen["width"],
    )


@SCREENS
def test_wall_is_one_sideways_surface_above_the_ledge(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Places are 16:9, never overlap, and fit between the top and the ledge."""
    with open_wall(browser, tmp_path, screen) as page:
        page_size = page.evaluate(
            "[document.documentElement.scrollWidth, document.documentElement.scrollHeight]"
        )
        assert page_size == [screen["width"], screen["height"]]
        ledge = page.locator(".ledge").bounding_box()
        assert ledge is not None
        assert ledge["y"] + ledge["height"] == screen["height"]
        assert page.get_by_role("searchbox", name="Search artwork").is_visible()
        assert page.get_by_role("button", name="Filters").is_visible()

        places = page.evaluate(PLACES)
        for left, top, right, bottom in places:
            assert 0 < top < bottom < ledge["y"]
            assert (right - left) / (bottom - top) == pytest.approx(16 / 9, abs=0.07)
        for index, (left, top, right, bottom) in enumerate(places):
            for other in places[index + 1 :]:
                apart = (
                    other[0] >= right
                    or other[2] <= left
                    or other[1] >= bottom
                    or other[3] <= top
                )
                assert apart

        moving = page.evaluate(
            """() => [...document.querySelectorAll('*')]
                .filter((node) => node.scrollWidth > node.clientWidth + 1 &&
                    getComputedStyle(node).overflowX === 'auto')
                .map((node) => node.className)"""
        )
        assert moving == ["wall-scroller"]


def test_rows_follow_the_available_height(browser: Browser, tmp_path: Path) -> None:
    """A desktop has four rows, a tall tablet five, and a phone one wide group."""
    with open_wall(browser, tmp_path, DESKTOP) as page:

        def rows(screen: dict[str, int]) -> int:
            """Count the lines of small artworks that the wall has room for."""
            resize(page, screen)
            places = page.evaluate(PLACES)
            smallest = min(bottom - top for _, top, _, bottom in places)
            return round((screen["height"] - 76 - 100) / (smallest + 24))

        assert rows(DESKTOP) == 4
        assert rows(TABLET) == 5
        assert rows({"width": 844, "height": 390}) == 2

        resize(page, PHONE)
        # Past the logo, which has a column of its own where there is no heading.
        page.evaluate(f"{SCROLL_LEFT} = 99")
        groups = sorted({left for left, *_ in page.evaluate(PLACES)})
        assert groups[0] == 22
        next_group = next(left for left in groups if left > PHONE["width"] * 0.8)
        assert next_group < PHONE["width"] - 20


@SCREENS
def test_wheel_and_keys_move_the_wall(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """A vertical wheel, arrow keys, Home, and End all move the wall sideways."""
    with open_wall(browser, tmp_path, screen) as page:
        page.mouse.move(200, 200)
        page.mouse.wheel(0, 300)
        page.wait_for_function(f"{SCROLL_LEFT} === 300")
        page.mouse.wheel(-100, 0)
        page.wait_for_function(f"{SCROLL_LEFT} === 200")

        page.keyboard.press("ArrowRight")
        page.wait_for_function(f"{SCROLL_LEFT} === 200 + {screen['width'] / 2}")
        page.keyboard.press("ArrowLeft")
        page.wait_for_function(f"{SCROLL_LEFT} === 200")
        page.keyboard.press("End")
        artwork_link(page, "Piece 129").wait_for()
        last = artwork_link(page, "Piece 129").bounding_box()
        assert last is not None and last["x"] + last["width"] <= screen["width"]
        page.keyboard.press("Home")
        page.wait_for_function(f"{SCROLL_LEFT} === 0")

        search = page.get_by_role("searchbox", name="Search artwork")
        with page.expect_response("**/api/art?*q=piece*"):
            search.fill("piece")
        artwork_link(page, "Piece 000").wait_for()
        search.press("End")
        search.press("ArrowLeft")
        assert page.evaluate(SCROLL_LEFT) == 0


def test_wheel_glides_and_wordmark_returns_to_the_start(
    browser: Browser, tmp_path: Path
) -> None:
    """Wheel notches add up without loss, and zooming is left to the browser."""
    with open_wall(browser, tmp_path, DESKTOP) as page:
        page.emulate_media(reduced_motion="no-preference")
        page.mouse.move(400, 300)
        for _ in range(3):
            page.mouse.wheel(0, 120)
        page.wait_for_function(f"{SCROLL_LEFT} === 360")

        prevented = page.evaluate(
            """() => !document.querySelector('.wall-scroller').dispatchEvent(
                new WheelEvent('wheel', { deltaY: 100, ctrlKey: true,
                    bubbles: true, cancelable: true }))"""
        )
        assert not prevented

        page.mouse.wheel(0, 2000)
        page.wait_for_function(f"{SCROLL_LEFT} > 500")
        page.get_by_role("button", name="Artwall, back to the start").click()
        page.wait_for_function(f"{SCROLL_LEFT} === 0")
        page.mouse.move(400, 300)
        page.mouse.wheel(0, 2000)
        page.wait_for_function(f"{SCROLL_LEFT} > 100")
        page.keyboard.press("Home")
        # A glide that went on would have moved the wall again by now.
        page.evaluate("() => new Promise((resolve) => setTimeout(resolve, 200))")
        assert page.evaluate(SCROLL_LEFT) == 0


@pytest.mark.parametrize("frames", [[0, 2, 5], [0, 5, 11], [0, 4, 7]])
def test_wheel_glide_ends_exactly(
    browser: Browser, tmp_path: Path, frames: list[int]
) -> None:
    """The browser rounds every step, which must not add up over a glide."""
    with open_wall(browser, tmp_path, DESKTOP) as page:
        page.emulate_media(reduced_motion="no-preference")
        page.evaluate(
            """(notches) => {
                const scroller = document.querySelector('.wall-scroller');
                let frame = 0;
                const turn = () => {
                    if (notches.includes(frame)) {
                        scroller.dispatchEvent(new WheelEvent('wheel',
                            { deltaY: 120, bubbles: true, cancelable: true }));
                    }
                    frame += 1;
                    if (frame <= Math.max(...notches)) {
                        requestAnimationFrame(turn);
                    }
                };
                requestAnimationFrame(turn);
            }""",
            frames,
        )
        page.wait_for_function(f"{SCROLL_LEFT} === 360")
        # A glide that went on would have moved the wall by now.
        next_frames(page)
        assert page.evaluate(SCROLL_LEFT) == 360


@SCREENS
def test_tab_follows_catalog_order_beyond_the_screen(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Tab reaches each artwork in turn and brings all of it into view."""
    with open_wall(browser, tmp_path, screen) as page:
        artwork_link(page, "Piece 000").focus()
        for index in range(1, 60):
            page.keyboard.press("Tab")
            # The next batch may still be loading, and focus waits in its place.
            page.wait_for_function(
                "(name) => document.activeElement.ariaLabel === name",
                arg=f"Piece {index:03d}, artist unknown",
            )
            left, right = page.evaluate(
                """() => {
                    const box = document.activeElement.getBoundingClientRect();
                    return [box.left, box.right];
                }"""
            )
            assert left >= 0 and right <= screen["width"]

        page.keyboard.press("Home")
        page.wait_for_function(f"{SCROLL_LEFT} === 0")
        page.keyboard.press("Tab")
        focused = page.evaluate("document.activeElement.ariaLabel")
        assert focused == "Piece 060, artist unknown"


def test_resizing_keeps_the_first_visible_artwork(
    browser: Browser, tmp_path: Path
) -> None:
    """Turning or resizing a screen keeps its artwork, without drifting."""
    with open_wall(browser, tmp_path, DESKTOP) as page:
        page.mouse.move(400, 300)
        page.mouse.wheel(0, 2600)
        page.wait_for_function(f"{SCROLL_LEFT} === 2600")
        first = page.evaluate(
            """() => [...document.querySelectorAll('#wall [data-artwork-id]')]
                .find((link) => {
                    const box = link.getBoundingClientRect();
                    return box.left + box.width / 2 >= 0;
                }).ariaLabel.split(',')[0]"""
        )
        for screen in (PHONE, TABLET, {"width": 844, "height": 390}, PHONE):
            resize(page, screen)
            box = artwork_link(page, first).bounding_box()
            assert box is not None
            assert box["x"] + box["width"] / 2 >= -1
            assert box["x"] < screen["width"]
        page.set_viewport_size(DESKTOP)
        page.wait_for_function(f"Math.abs({SCROLL_LEFT} - 2600) < 3")


def test_label_shows_on_pointing_and_on_keyboard_focus(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall has no text until an artwork is pointed at or focused."""
    sidecar = tmp_path / "art" / "Piece_001.json"
    sidecar.parent.mkdir()
    sidecar.write_text('{"title": "Harbor", "artist": "Ada Vale"}', encoding="utf-8")
    with open_wall(browser, tmp_path, DESKTOP, count=40) as page:
        label = page.locator(".hanging-label")
        assert page.locator("#wall").inner_text().strip() == ""

        artwork_link(page, "Harbor").hover()
        assert label.inner_text().split("\n") == ["Harbor", "Ada Vale"]
        page.mouse.move(5, 5)
        label.wait_for(state="detached")


@SCREENS
def test_label_stays_inside_the_screen(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """A long title on a narrow artwork is never cut off."""
    (tmp_path / "art").mkdir()
    title = "A very long title that certainly needs more than a single line"
    for index in range(24):
        picture = tmp_path / "art" / f"Piece_{index:03d}.png"
        Image.new("RGB", (200, 600), (index, 40, 60)).save(picture)
        picture.with_suffix(".json").write_text(
            f'{{"title": "{title} {index}"}}', encoding="utf-8"
        )
    with open_wall(browser, tmp_path, screen, count=0) as page:
        artwork_link(page, f"{title} 0").focus()
        label = page.locator(".hanging-label")
        for index in range(1, 24):
            page.keyboard.press("Tab")
            label.get_by_text(f"{title} {index}", exact=True).wait_for()
            box = label.bounding_box()
            assert box is not None
            assert box["x"] >= 0
            assert box["x"] + box["width"] <= screen["width"]
            assert box["y"] + box["height"] <= screen["height"] - 72


@SCREENS
def test_artwork_of_any_shape_hangs_whole(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Tall, wide, and square artwork is centered in its place, never cropped."""
    shapes = {"Panorama": (1200, 300), "Square": (400, 400), "Tall": (300, 900)}
    (tmp_path / "art").mkdir()
    for name, size in shapes.items():
        Image.new("RGB", size, (90, 40, 20)).save(tmp_path / "art" / f"{name}.png")
    with open_wall(browser, tmp_path, screen, count=0) as page:
        for name, (width, height) in shapes.items():
            link = artwork_link(page, name)
            link.locator("[data-picture='loaded']").wait_for()
            place = link.bounding_box()
            picture = link.locator("img").bounding_box()
            assert place is not None and picture is not None
            ratio = picture["width"] / picture["height"]
            assert ratio == pytest.approx(width / height, rel=0.03)
            assert picture["width"] <= place["width"]
            assert picture["height"] <= place["height"]
            for start, length in (("x", "width"), ("y", "height")):
                center = picture[start] + picture[length] / 2
                assert center == pytest.approx(place[start] + place[length] / 2, abs=1)

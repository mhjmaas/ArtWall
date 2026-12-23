"""Browser coverage for the two sizes of thumbnails, on the wall and on the way to an
artwork's page."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page, Request, Route, expect

from pages.wall import artwork_link, wait_for_artwork
from support.server import running_server
from support.waiting import next_frames, released, wait_until

DESKTOP = {"width": 1440, "height": 900}
SHARP = {"viewport": DESKTOP, "device_scale_factor": 2}
SMALL = re.compile(r"/api/art/thumbnail\?.*size=small")
# An address without a size is that of the large one.
LARGE = re.compile(r"/api/art/thumbnail\?(?!.*size=)")
ORIGINAL = "**/api/art/original*"
RANDOM = "**/api/art/random?*"
PREVIEW = ".detail-picture .picture-preview"

# What every artwork on the screen shows: the width of its picture, and that of its
# place in the pixels of the screen. The picture is 0 wide while there is none.
SHOWN = """() => [...document.querySelectorAll('#wall [data-artwork-id]')]
    .filter((link) => {
        const { left, right } = link.getBoundingClientRect();
        return right > 0 && left < innerWidth;
    })
    .map((link) => {
        const image = link.querySelector('img');
        const loaded = link.querySelector("[data-picture='loaded']") !== null;
        return {
            width: loaded ? image.naturalWidth : 0,
            pixels: image.clientWidth * devicePixelRatio,
        };
    })"""

# Notes how often a place that had a picture has none, at every frame of the page.
WATCH_LOST = """() => {
    const shown = new WeakSet();
    window.lost = 0;
    const look = () => {
        for (const place of document.querySelectorAll('#wall [data-picture]')) {
            if (place.dataset.picture === 'loaded') {
                shown.add(place);
            } else if (shown.has(place)) {
                window.lost += 1;
            }
        }
        requestAnimationFrame(look);
    };
    look();
}"""

# The middle of every artwork, where that is on the screen.
MIDDLES = """() => [...document.querySelectorAll('#wall .picture-opening')]
    .map((opening) => opening.getBoundingClientRect())
    .map(({ left, top, width, height }) => [left + width / 2, top + height / 2])
    .filter(([x]) => x > 0 && x < innerWidth)"""


@contextmanager
def sharp_wall(
    browser: Browser, tmp_path: Path, count: int = 30, **options: object
) -> Iterator[Page]:
    """Open a wall of artworks that are larger than any thumbnail."""
    art = tmp_path / "art"
    art.mkdir()
    for index in range(count):
        picture = Image.new("RGB", (1600, 900), (index * 3, 60, 90))
        picture.save(art / f"Piece_{index:03d}.png", compress_level=1)
    with running_server(art, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, **{**SHARP, **options})
        # Its thumbnail would load too, whichever artwork it is.
        page.route(RANDOM, lambda route: route.abort())
        yield page


def wait_for_pictures(page: Page) -> None:
    """Wait until everything on the screen has a picture."""
    wait_for_artwork(page)
    page.wait_for_function(f"() => ({SHOWN})().every(({{ width }}) => width > 0)")


def wait_for_preview(page: Page, width: int) -> None:
    page.wait_for_function(
        "([preview, width]) => document.querySelector(preview)?.naturalWidth === width",
        arg=[PREVIEW, width],
    )


def test_small_places_have_small_pictures(browser: Browser, tmp_path: Path) -> None:
    """Large places stay sharp on a screen of high density."""
    with sharp_wall(browser, tmp_path) as page:
        page.goto("/")
        wait_for_pictures(page)
        shown = page.evaluate(SHOWN)
        assert {picture["width"] for picture in shown} == {640, 1280}
        for picture in shown:
            assert (picture["width"] == 1280) == (picture["pixels"] > 800)


def test_an_ordinary_screen_needs_only_small_pictures(
    browser: Browser, tmp_path: Path
) -> None:
    """The same places have half as many pixels there."""
    with sharp_wall(browser, tmp_path, device_scale_factor=1) as page:
        page.goto("/")
        wait_for_pictures(page)
        assert {picture["width"] for picture in page.evaluate(SHOWN)} == {640}


def painted(page: Page) -> list[tuple[int, ...]]:
    """Return the color in the middle of every artwork, as it is on the screen."""
    screen = Image.open(BytesIO(page.screenshot())).convert("RGB")
    middles = page.evaluate(MIDDLES)
    colors = [screen.getpixel((int(2 * x), int(2 * y))) for x, y in middles]
    return [color for color in colors if isinstance(color, tuple)]


def test_a_place_that_grows_keeps_its_picture(browser: Browser, tmp_path: Path) -> None:
    """No frame is empty while the larger pictures load, and as they take over."""
    held: list[Route] = []
    with sharp_wall(browser, tmp_path, reduced_motion="no-preference") as page:
        page.goto("/")
        for _ in range(2):
            page.get_by_role("button", name="Step back").click()
        wait_for_pictures(page)
        page.route(LARGE, held.append)
        page.evaluate(WATCH_LOST)
        for _ in range(4):
            page.get_by_role("button", name="Step closer").click()
        wait_until(page, lambda: len(held) >= 4, "larger pictures")
        page.wait_for_function(
            "document.getAnimations().every((one) => one.playState !== 'running')"
        )
        assert any(picture["width"] == 640 for picture in page.evaluate(SHOWN))
        before = painted(page)
        assert before

        page.unroute(LARGE)
        for route in held:
            route.continue_()
            for color, first in zip(painted(page), before, strict=True):
                assert color == pytest.approx(first, abs=4)
        page.wait_for_function(
            f"() => ({SHOWN})().every(({{ width }}) => width === 1280)"
        )
        assert page.evaluate("window.lost") == 0


def test_a_larger_picture_that_fails_leaves_the_small_one(
    browser: Browser, tmp_path: Path
) -> None:
    with sharp_wall(browser, tmp_path) as page:
        page.goto("/")
        for _ in range(2):
            page.get_by_role("button", name="Step back").click()
        wait_for_pictures(page)
        page.route(LARGE, lambda route: route.fulfill(status=422))
        with page.expect_response(LARGE):
            for _ in range(4):
                page.get_by_role("button", name="Step closer").click()
        next_frames(page)
        assert all(picture["width"] > 0 for picture in page.evaluate(SHOWN))
        expect(page.get_by_text("Picture unavailable")).to_have_count(0)


@pytest.mark.parametrize("motion", ["reduce", "no-preference"])
def test_the_page_of_a_small_artwork_opens_with_a_picture(
    browser: Browser, tmp_path: Path, motion: str
) -> None:
    """The small one shows only until the large one is there, before the original."""
    held: list[Route] = []
    with sharp_wall(
        browser, tmp_path, device_scale_factor=1, reduced_motion=motion
    ) as page:
        page.route(ORIGINAL, lambda route: None)
        page.goto("/")
        wait_for_pictures(page)
        page.route(LARGE, held.append)
        artwork_link(page, "Piece 004").click()
        preview = page.locator(PREVIEW)
        wait_for_preview(page, 640)
        expect(preview).to_have_css("opacity", "1")

        wait_until(page, lambda: bool(held), "the large picture")
        released(page, held.pop(0))
        wait_for_preview(page, 1280)
        expect(preview).to_have_css("opacity", "1")


def test_pointing_at_an_artwork_loads_what_its_page_opens_with(
    browser: Browser, tmp_path: Path
) -> None:
    """So that the page never shows the small one."""
    with sharp_wall(browser, tmp_path, device_scale_factor=1) as page:
        page.route(ORIGINAL, lambda route: None)
        page.goto("/")
        wait_for_pictures(page)
        with page.expect_response(LARGE) as large:
            artwork_link(page, "Piece 004").hover()
        large.value.finished()
        next_frames(page)
        page.route(LARGE, lambda route: None)
        artwork_link(page, "Piece 004").click()
        wait_for_preview(page, 1280)


def test_the_wall_comes_back_with_the_large_picture_it_has(
    browser: Browser, tmp_path: Path
) -> None:
    """An artwork that was first seen on its page is not loaded a second time."""
    with sharp_wall(browser, tmp_path, 1, device_scale_factor=1) as page:
        small: list[str] = []
        page.on(
            "request",
            lambda request: (
                small.append(request.url) if "size=small" in request.url else None
            ),
        )
        page.goto("/")
        with page.expect_response(SMALL):
            page.reload()
        address = artwork_link(page, "Piece 000").get_attribute("href")
        assert address is not None
        page.goto(address)
        wait_for_preview(page, 1280)
        small.clear()
        page.keyboard.press("Escape")
        wait_for_pictures(page)
        assert page.evaluate(SHOWN)[0]["width"] == 1280
        assert small == []


def test_a_trip_loads_the_wall_around_its_end_in_one_size(
    browser: Browser, tmp_path: Path
) -> None:
    """Each artwork in the one that its place there needs. Only the work itself, and
    those that hang beside it on its page, are needed large as well."""
    with sharp_wall(browser, tmp_path, 80, reduced_motion="no-preference") as page:
        page.goto("/")
        wait_for_pictures(page)
        works = page.request.get("/api/art?limit=48&offset=40").json()["items"]
        choice = {"artwork": works[30], "position": 70}
        page.route(RANDOM, lambda route: route.fulfill(json=choice))
        with page.expect_response(RANDOM):
            page.reload()
        wait_for_pictures(page)
        sizes: dict[str, set[str]] = {}

        def note(request: Request) -> None:
            address, _, size = request.url.partition("&size=")
            if "/api/art/thumbnail" in address:
                sizes.setdefault(address, set()).add(size)

        page.on("request", note)
        page.get_by_role("button", name="Random work").click()
        page.get_by_role("heading", level=1, name="Piece 070").wait_for()
        page.wait_for_function("document.documentElement.dataset.trip === undefined")
        on_page = [works[index]["thumbnail_url"] for index in (29, 30, 31, 32)]
        twice = {address for address, asked in sizes.items() if len(asked) > 1}
        assert len(sizes) > 10
        assert all(address.endswith(tuple(on_page)) for address in twice)

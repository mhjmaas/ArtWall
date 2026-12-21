"""Browser coverage for loading thumbnails and for keeping them in memory."""

from __future__ import annotations

from collections import Counter
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image
from playwright.sync_api import Browser, Page, Route

from pages.wall import wait_for_artwork
from support.files import hang_pictures
from support.server import running_server
from support.waiting import next_frames, wait_until

DESKTOP = {"width": 1440, "height": 900}
THUMBNAILS = "**/api/art/thumbnail*"
RANDOM = "**/api/art/random?*"
ON_SCREEN = """() => [...document.querySelectorAll('[data-artwork-id]')]
    .filter((link) => {
        const { left, right } = link.getBoundingClientRect();
        return right > 0 && left < window.innerWidth;
    })"""
# Whether every artwork on the wall with one of these contents has its picture.
LOADED = """(contents) => [...document.querySelectorAll('[data-artwork-id]')]
    .filter((link) => contents.includes(link.dataset.artworkId.split(':')[1]))
    .every((link) => !link.querySelector("[data-picture='loading']"))"""
ALL_ON_SCREEN_LOADED = f"""() => {{
    const links = ({ON_SCREEN})();
    return links.length > 5 &&
        links.every((link) => link.querySelector("[data-picture='loaded']"));
}}"""


def content_hash(artwork_id: str) -> str:
    """Return the part of an Artwork ID that duplicates share."""
    return artwork_id.split(":")[1]


def requested(route: Route) -> str:
    """Return the content that a thumbnail request is for."""
    return content_hash(parse_qs(urlsplit(route.request.url).query)["id"][0])


def hashes_on_screen(page: Page) -> set[str]:
    """Return the content of the artworks on screen."""
    ids = page.evaluate(f"() => ({ON_SCREEN})().map((link) => link.dataset.artworkId)")
    return {content_hash(artwork_id) for artwork_id in ids}


def test_artwork_on_screen_stays_in_memory_when_it_is_full(
    browser: Browser, tmp_path: Path
) -> None:
    """Artwork on screen loads once, even when it does not fit under the cap."""
    hang_pictures(tmp_path / "art", 160)
    # It decodes to 64MB, so 8 of these fill the memory for thumbnails.
    large = BytesIO()
    Image.new("RGB", (4000, 4000), (60, 80, 100)).save(large, format="WEBP")
    requests: Counter[str] = Counter()

    def answer(route: Route) -> None:
        requests[requested(route)] += 1
        route.fulfill(body=large.getvalue(), content_type="image/webp")

    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(viewport=DESKTOP, reduced_motion="reduce")
        page.route(THUMBNAILS, answer)
        # Its thumbnail would load too, whichever artwork it is.
        page.route(RANDOM, lambda route: route.abort())
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        page.wait_for_function(ALL_ON_SCREEN_LOADED)
        # Nothing tells when a picture would load a second time, so this gives it
        # a moment.
        page.wait_for_timeout(1000)
        first = hashes_on_screen(page)
        assert len(first) > 8
        assert set(requests.values()) == {1}
        # An evicted picture's address no longer works.
        assert page.evaluate(
            f"""() => Promise.all(({ON_SCREEN})().map((link) =>
                fetch(link.querySelector('img').src).then(() => true, () => false)
            ))"""
        ) == [True] * len(page.evaluate(ON_SCREEN))

        page.keyboard.press("End")
        page.wait_for_function(ALL_ON_SCREEN_LOADED)
        assert not first & hashes_on_screen(page)

        # What left the screen made room, so it loads again, and only once.
        page.keyboard.press("Home")
        page.wait_for_function(ALL_ON_SCREEN_LOADED)
        # As above, a third time would come late.
        page.wait_for_timeout(1000)
        assert hashes_on_screen(page) == first
        assert {requests[artwork] for artwork in first} == {2}


def test_artwork_on_screen_loads_before_the_rest(
    browser: Browser, tmp_path: Path
) -> None:
    """A jump drops what waits behind it, and the new screen loads first."""
    hang_pictures(tmp_path / "art", 160)
    held: list[Route] = []

    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(viewport=DESKTOP, reduced_motion="reduce")
        page.route(THUMBNAILS, held.append)
        # Its thumbnail would load too, whichever artwork it is.
        page.route(RANDOM, lambda route: route.abort())
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        wait_until(page, lambda: len(held) >= 4, "four thumbnails")
        next_frames(page)
        # Other requests keep a free connection while thumbnails load.
        assert len(held) == 4
        started = {requested(route) for route in held}
        assert started <= hashes_on_screen(page)

        page.keyboard.press("End")
        page.wait_for_function("() => !document.querySelector('[data-empty-place]')")
        next_frames(page)
        on_screen = hashes_on_screen(page)
        order: list[str] = []
        while True:
            # The page asks for the next thumbnail before it shows the last one.
            wait_until(
                page,
                lambda: bool(held) or page.evaluate(LOADED, order),
                "another thumbnail, or the last one shown",
            )
            next_frames(page)
            if not held:
                break
            route = held.pop(0)
            order.append(requested(route))
            route.continue_()

        assert set(order[:4]) == started
        assert set(order[4 : 4 + len(on_screen)]) == on_screen
        assert len(order) > 4 + len(on_screen)

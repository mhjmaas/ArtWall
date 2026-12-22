"""Browser coverage for the shared look: type, light, frames, and controls."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page, Route

from pages.filter_drawer import folder, open_filters
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from pages.wall_menu import open_menu
from support.addresses import plain
from support.files import artwork_id_of, make_image
from support.server import running_server

EVENING = "document.documentElement.dataset.light = 'evening'"

# Reports each visible text whose contrast with the nearest painted background
# is under 4.5:1, or whose size is under 15px.
TEXT_PROBLEMS = """() => {
    const canvas = document.createElement('canvas').getContext('2d');
    const rgb = (color) => {
        canvas.clearRect(0, 0, 1, 1);
        canvas.fillStyle = color;
        canvas.fillRect(0, 0, 1, 1);
        return [...canvas.getImageData(0, 0, 1, 1).data];
    };
    const luminance = (color) => {
        const [r, g, b] = color.slice(0, 3).map((value) => {
            const part = value / 255;
            return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
        });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const contrast = (first, second) => {
        const [low, high] = [luminance(first), luminance(second)].sort((a, b) => a - b);
        return (high + 0.05) / (low + 0.05);
    };
    const background = (element) => {
        for (let node = element; node; node = node.parentElement) {
            const color = rgb(getComputedStyle(node).backgroundColor);
            if (color[3] === 255) return color;
        }
        throw new Error('No painted background');
    };
    const problems = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
        const element = walker.currentNode.parentElement;
        const text = walker.currentNode.textContent.trim();
        if (!text || !element.checkVisibility() || element.closest('noscript')) continue;
        const style = getComputedStyle(element);
        const ratio = contrast(rgb(style.color), background(element));
        if (ratio < 4.5 || parseFloat(style.fontSize) < 15) {
            problems.push(`${text}: ${ratio.toFixed(2)}, ${style.fontSize}`);
        }
    }
    return problems;
}"""

SMALL_TARGETS = """() =>
    [...document.querySelectorAll('a, button, input, summary')]
        .filter((element) => element.checkVisibility())
        .map((element) => [element, element.getBoundingClientRect()])
        .filter(([, box]) => box.width < 44 || box.height < 44)
        .map(([element, box]) =>
            `${element.outerHTML.slice(0, 80)} ${box.width}x${box.height}`)
"""


@contextmanager
def open_wall(
    browser: Browser, art_root: Path, data_dir: Path, **options: object
) -> Iterator[Page]:
    """Open the wall of a fresh server once its artwork hangs."""
    with running_server(art_root, data_dir) as base_url:
        page = browser.new_page(base_url=base_url, **options)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def test_fonts_and_license_are_served_by_artwall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Both type families load without any request leaving the machine."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page()
        requests: list[str] = []
        page.on("request", lambda request: requests.append(request.url))
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        page.evaluate("document.fonts.ready")

        loaded = page.evaluate(
            "[...document.fonts].filter(({status}) => status === 'loaded')"
            ".map(({family}) => family.replaceAll('\"', ''))"
        )
        assert {"Ysabeau", "Ysabeau Office"} <= set(loaded)
        remote = [url for url in requests if not url.startswith((base_url, "blob:"))]
        assert remote == []
        assert any(urlsplit(url).path.endswith(".woff2") for url in requests)

        license_text = page.request.get(f"{base_url}/static/ysabeau-OFL.txt")
        assert license_text.ok
        assert "SIL Open Font License" in license_text.text()


def test_frame_follows_the_content_hash(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A frame belongs to the content, wherever it hangs in the results."""
    for index in range(40):
        make_image(art_root / "Many" / f"Piece_{index:02d}.png", (index, 40, 60))

    wide = {"width": 2400, "height": 900}
    with open_wall(browser, art_root, tmp_path / "data", viewport=wide) as page:
        frames: dict[str, str] = page.evaluate(
            """() => Object.fromEntries(
                [...document.querySelectorAll('[data-artwork-id]')].map((card) => [
                    card.ariaLabel.split(',')[0],
                    card.querySelector('[data-frame]').dataset.frame,
                ]))"""
        )
        assert len(frames) > 12
        counts = Counter(frames.values())
        assert set(counts) <= {"black", "walnut", "oak", "white"}
        assert len(counts) > 1
        assert counts.most_common(1)[0][0] == "black"

        page.get_by_role("searchbox", name="Search artwork").fill("Sunset")
        wait_for_titles(page, ["Sunset One"])
        frame = page.locator("#wall [data-frame]").get_attribute("data-frame")
        assert frame == frames["Sunset One"]


def test_framed_picture_shows_loading_then_loaded_or_unavailable(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Loading is a plain solid color; a failed picture says so in its frame."""
    Image.new("RGB", (20, 60), (9, 9, 9)).save(art_root / "Blue_Tall.png")
    failing = [artwork_id_of(picture) for picture in art_root.rglob("Blue*.png")]
    held: list[Route] = []
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.route("**/api/art/thumbnail*", held.append)
        page.goto(base_url, wait_until="domcontentloaded")
        page.locator("[data-picture='loading']").first.wait_for()
        assert page.locator("[data-picture='loading']").first.inner_text() == ""

        page.unroute("**/api/art/thumbnail*")
        page.route(
            "**/api/art/thumbnail*",
            lambda route: (
                route.abort()
                if any(one in plain(route.request.url) for one in failing)
                else route.continue_()
            ),
        )
        page.reload(wait_until="domcontentloaded")
        sunset = artwork_link(page, "Sunset One")
        sunset.locator("[data-picture='loaded']").wait_for()
        tall = artwork_link(page, "Blue Tall")
        tall.get_by_text("Picture unavailable", exact=True).wait_for()
        assert tall.locator(".picture-opening").evaluate(
            "(node) => node.scrollWidth <= node.clientWidth"
        )
        page.keyboard.press("End")
        blue = artwork_link(page, "Blue Ray")
        blue.get_by_text("Picture unavailable", exact=True).wait_for()


def test_frame_fits_the_shape_of_the_artwork(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A 4:3 artwork hangs whole in a frame of its own shape."""
    with open_wall(browser, art_root, tmp_path / "data") as page:
        size = page.locator("#wall img").first.bounding_box()
        assert size is not None
        assert size["width"] / size["height"] == pytest.approx(32 / 24, abs=0.02)


@pytest.mark.parametrize("light", ["daylight", "evening"])
def test_text_is_readable_in_both_lights(
    browser: Browser, art_root: Path, tmp_path: Path, light: str
) -> None:
    """One root attribute changes the light and text stays readable."""
    with open_wall(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        wall = page.locator(".wall-surface").first
        daylight = wall.evaluate("(node) => getComputedStyle(node).backgroundColor")
        assert daylight == "rgb(185, 195, 191)"
        if light == "evening":
            page.evaluate(EVENING)
            evening = wall.evaluate("(node) => getComputedStyle(node).backgroundColor")
            assert evening == "rgb(57, 66, 63)"
        open_menu(page)
        assert page.evaluate(TEXT_PROBLEMS) == []
        open_filters(page)
        folder(page, "Albums").check()
        assert page.evaluate(TEXT_PROBLEMS) == []

        page.keyboard.press("Escape")
        # Where the panel was, the pointer is on the artwork already.
        page.mouse.move(5, 5)
        artwork_link(page, "Sunset One").hover()
        page.locator(".hanging-label").wait_for()
        assert page.evaluate(TEXT_PROBLEMS) == []

        artwork_link(page, "Sunset One").click()
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()
        favorite = page.get_by_role("button", name="Favorite")
        assert (
            favorite.evaluate("(node) => getComputedStyle(node).color")
            == "rgb(22, 28, 26)"
        )
        page.get_by_role("button", name="File details").click()
        assert page.evaluate(TEXT_PROBLEMS) == []


def test_controls_are_large_enough_to_touch(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Phone controls on the wall and the detail page are at least 44px."""
    with open_wall(
        browser,
        art_root,
        tmp_path / "data",
        viewport={"width": 390, "height": 844},
        has_touch=True,
    ) as page:
        open_menu(page)
        assert page.evaluate(SMALL_TARGETS) == []
        open_filters(page)
        assert page.evaluate(SMALL_TARGETS) == []
        assert page.evaluate("document.documentElement.scrollWidth") == 390
        page.keyboard.press("Escape")
        artwork_link(page, "Sunset One").click()
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()
        page.get_by_role("button", name="File details").click()
        assert page.evaluate(SMALL_TARGETS) == []


def test_controls_show_keyboard_focus(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Every stop in the tab order is visibly marked."""
    with open_wall(browser, art_root, tmp_path / "data") as page:
        for _ in range(12):
            page.keyboard.press("Tab")
            marked = page.evaluate(
                """() => {
                    const marks = (element) => {
                        const style = getComputedStyle(element);
                        return style.outlineStyle === 'solid' &&
                            parseFloat(style.outlineWidth) >= 2;
                    };
                    const active = document.activeElement;
                    return active === document.body || marks(active) ||
                        marks(active.parentElement);
                }"""
            )
            assert marked, page.evaluate("document.activeElement.outerHTML")


def test_reduced_motion_stops_movement(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Frames lift under the pointer only when motion is welcome."""
    lifted = """() => {
        const frame = document.querySelector('#wall .framed-picture');
        return getComputedStyle(frame).transform !== 'none' &&
            !getComputedStyle(frame).transform.endsWith(' 0, 0)') &&
            !getComputedStyle(frame).transform.endsWith(', 0)');
    }"""
    with open_wall(
        browser, art_root, tmp_path / "data", reduced_motion="no-preference"
    ) as page:
        card = page.locator("#wall [data-artwork-id]").first
        card.locator(".framed-picture").hover()
        page.wait_for_function(lifted)

        page.emulate_media(reduced_motion="reduce")
        assert not page.evaluate(lifted)
        durations = page.evaluate(
            """() => [...document.querySelectorAll('*')].flatMap((element) =>
                getComputedStyle(element).transitionDuration.split(', '))"""
        )
        assert set(durations) == {"0s"}

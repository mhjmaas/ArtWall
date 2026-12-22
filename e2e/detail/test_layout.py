"""Browser coverage for where the artwork and its label hang on each screen."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, FloatRect, Locator, Page, expect

from pages.detail import label_of, opened_artwork
from support.files import describe_sunset
from support.numbered_walls import wait_for_detail

DESKTOP = {"width": 1440, "height": 900}
SMALL_DESKTOP = {"width": 1280, "height": 660}
LOW_WINDOW = {"width": 1280, "height": 500}
TABLET = {"width": 820, "height": 1180}
LANDSCAPE_TABLET = {"width": 1180, "height": 820}
PHONE = {"width": 390, "height": 844}
LANDSCAPE_PHONE = {"width": 844, "height": 390}

LEDGE_HEIGHT = 76


def box_of(locator: Locator) -> FloatRect:
    """Return where a visible element is on the screen."""
    box = locator.bounding_box()
    assert box is not None
    return box


def bottom_of(box: FloatRect) -> float:
    """Return the lower edge of a box."""
    return box["y"] + box["height"]


def wait_for_still_frame(page: Page) -> None:
    """Wait until the opening motion has ended."""
    page.wait_for_function(
        "() => document.getAnimations().every(({playState}) => playState !== 'running')"
    )


@pytest.mark.parametrize("viewport", [DESKTOP, SMALL_DESKTOP])
def test_label_hangs_to_the_right_on_wide_screens(
    browser: Browser, art_root: Path, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """Artwork and label share the screen, with room for neighbors at the edges."""
    Image.new("RGB", (160, 90), (190, 80, 45)).save(art_root / "Albums/Sunset_One.jpg")
    with opened_artwork(
        browser, art_root, tmp_path / "data", viewport=viewport
    ) as page:
        wait_for_still_frame(page)
        frame = box_of(page.locator(".detail-picture .framed-picture"))
        label = box_of(label_of(page))

        assert label["x"] == pytest.approx(frame["x"] + frame["width"] + 54, abs=2)
        assert label["y"] == pytest.approx(frame["y"], abs=2)
        assert frame["x"] >= 97
        assert viewport["width"] - (label["x"] + label["width"]) >= 97
        assert bottom_of(frame) < viewport["height"] - LEDGE_HEIGHT
        assert frame["width"] > viewport["width"] / 2
        assert page.evaluate(
            "document.documentElement.scrollHeight === window.innerHeight"
        )


@pytest.mark.parametrize(
    "viewport", [PHONE, TABLET, LANDSCAPE_PHONE, LANDSCAPE_TABLET, LOW_WINDOW]
)
def test_label_hangs_below_on_small_screens(
    browser: Browser, art_root: Path, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """The whole artwork fits the screen and the page scrolls to the label."""
    describe_sunset(art_root, title="Sunset One", description="Dusk. " * 400)
    with opened_artwork(
        browser, art_root, tmp_path / "data", viewport=viewport
    ) as page:
        wait_for_still_frame(page)
        frame = box_of(page.locator(".detail-picture .framed-picture"))
        assert box_of(label_of(page))["y"] > bottom_of(frame)
        assert bottom_of(frame) <= viewport["height"] - 72

        details = page.get_by_role("button", name="File details")
        details.click()
        modified = page.get_by_text("Modified", exact=True)
        page.mouse.move(viewport["width"] / 2, 100)
        page.mouse.wheel(0, 20_000)
        expect(modified).to_be_in_viewport()
        page.wait_for_function(
            "() => Math.ceil(window.scrollY + window.innerHeight)"
            " >= document.documentElement.scrollHeight"
        )
        ledge = box_of(page.get_by_role("banner"))
        assert bottom_of(ledge) == pytest.approx(viewport["height"], abs=1)
        assert bottom_of(box_of(label_of(page))) < ledge["y"]
        assert (
            page.evaluate("document.documentElement.scrollWidth") == viewport["width"]
        )


@pytest.mark.parametrize(
    "viewport", [DESKTOP, SMALL_DESKTOP, LOW_WINDOW, TABLET, PHONE, LANDSCAPE_PHONE]
)
def test_long_words_stay_readable_and_reachable(
    browser: Browser, art_root: Path, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """Long titles and descriptions wrap, and everything can be scrolled to."""
    title = "Sunset " + "Unbreakable" * 12
    describe_sunset(
        art_root,
        title=title,
        artist="Painter" * 20,
        description="A long evening by the water. " * 120 + "The end.",
        collections=["Collection" * 12],
        tags=["tag" * 40],
    )
    with opened_artwork(
        browser, art_root, tmp_path / "data", link_title=title, viewport=viewport
    ) as page:
        label = label_of(page)
        assert label.evaluate("(node) => node.scrollWidth <= node.clientWidth")
        assert (
            page.evaluate("document.documentElement.scrollWidth") == viewport["width"]
        )
        toggle = label.get_by_role("button", name="File details")
        toggle.focus()
        toggle.press("Enter")
        modified = label.get_by_text("Modified", exact=True)
        expect(modified).to_be_in_viewport()
        assert bottom_of(box_of(modified)) < box_of(page.get_by_role("banner"))["y"]
        favorite = page.get_by_role("button", name="Favorite")
        expect(favorite).to_be_in_viewport(ratio=1)


def test_tall_artwork_is_shown_whole(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """An artwork in another shape than the Frame's is not cropped."""
    Image.new("RGB", (90, 160), (9, 9, 9)).save(art_root / "Tall.png")
    with opened_artwork(
        browser, art_root, tmp_path / "data", link_title="Tall"
    ) as page:
        wait_for_still_frame(page)
        picture = box_of(page.get_by_role("img", name="Tall"))
        assert picture["width"] / picture["height"] == pytest.approx(90 / 160, abs=0.01)
        assert bottom_of(picture) < DESKTOP["height"] - LEDGE_HEIGHT


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_opening_moves_toward_the_artwork_when_motion_is_welcome(
    browser: Browser, art_root: Path, tmp_path: Path, motion: str
) -> None:
    """Opened by its address, the frame comes closer, or is simply there with
    reduced motion. From the wall, the zoom brings it closer instead."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion=motion
    ) as page:
        page.reload()
        page.locator(".detail-label[aria-busy='false']").wait_for()
        duration = page.locator(".detail-picture").evaluate(
            "(node) => parseFloat(getComputedStyle(node).animationDuration)"
        )
        assert (duration == 0) == (motion == "reduce")


def test_neighbors_hang_at_both_edges_on_wide_screens(
    browser: Browser, tmp_path: Path
) -> None:
    """They are framed thumbnails as high as the artwork, partly in view."""
    (tmp_path / "art").mkdir()
    sizes = {"A": (160, 90), "B": (160, 90), "C": (90, 160)}
    for shade, (name, size) in enumerate(sizes.items()):
        Image.new("RGB", size, (90, 40, shade)).save(tmp_path / "art" / f"{name}.png")
    with opened_artwork(
        browser,
        tmp_path / "art",
        tmp_path / "data",
        link_title="B",
        reduced_motion="reduce",
    ) as page:
        originals: list[str] = []
        page.on(
            "request",
            lambda request: (
                originals.append(request.url) if "original" in request.url else None
            ),
        )
        main = page.locator(".detail-picture .framed-picture").bounding_box()
        label = label_of(page).bounding_box()
        left = page.get_by_role("link", name="Previous: A")
        right = page.get_by_role("link", name="Next: C")
        left.locator("[data-picture='loaded']").wait_for()
        right.locator("[data-picture='loaded']").wait_for()
        before = left.locator(".framed-picture").bounding_box()
        after = right.locator(".framed-picture").bounding_box()
        assert main and label and before and after
        assert originals == []
        for neighbor in (before, after):
            assert neighbor["y"] == pytest.approx(main["y"], abs=1)
            assert neighbor["height"] == pytest.approx(main["height"], abs=1)
        assert before["width"] == pytest.approx(main["width"], abs=1)
        assert before["x"] < 0
        assert before["x"] + before["width"] == pytest.approx(main["x"] - 54, abs=1)
        assert after["x"] == pytest.approx(label["x"] + label["width"] + 54, abs=1)
        assert after["width"] < after["height"]
        assert after["x"] < DESKTOP["width"] < after["x"] + after["width"]

        right.click(position={"x": 10, "y": 100})
        wait_for_detail(page, "C")
        page.get_by_role("link", name="Previous: B").focus()
        page.keyboard.press("Enter")
        wait_for_detail(page, "B")
        page.keyboard.press("Enter")
        wait_for_detail(page, "A")
        # Nothing hangs before the first artwork, so its link is gone.
        assert page.get_by_role("link", name="Previous:").count() == 0
        expect(page.get_by_role("main")).to_be_focused()

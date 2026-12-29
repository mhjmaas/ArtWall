"""Browser test helpers for the Frames: simulated TVs, connecting them, and the send
button that goes to them."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from playwright.sync_api import Browser, Locator, Page

from pages.setup import open_part
from pages.wall import wait_for_artwork
from support.fake_frame import FakeFrame, running
from support.folder_walls import DESKTOP
from support.server import running_server


@contextmanager
def frames_on(*names: str) -> Iterator[list[FakeFrame]]:
    """Run a simulated TV for each name, without a hardware address, so that Artwall
    never tries to wake one on the real network."""
    if not names:
        yield []
        return
    tv = FakeFrame(name=names[0], device_id=f"uuid:{names[0]}", mac=None)
    with running(tv), frames_on(*names[1:]) as others:
        yield [tv, *others]


def three_works(art_root: Path) -> None:
    """Hang a landscape, a portrait, and a square work."""
    for title, size in {
        "Beach": (320, 180),
        "Tall Trees": (180, 320),
        "Square": (240, 240),
    }.items():
        image = Image.new("RGB", size, (190, 80, 45))
        ImageDraw.Draw(image).rectangle((20, 20, 90, 60), (30, 60, len(title)))
        art_root.mkdir(exist_ok=True)
        image.save(art_root / f"{title}.png")


@contextmanager
def wall_with_frames(
    browser: Browser,
    tmp_path: Path,
    *tvs: FakeFrame,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open the wall of a fresh server to which these TVs are connected already."""
    three_works(tmp_path / "art")
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        for tv in tvs:
            added = page.request.post("/api/frames", data={"address": tv.address})
            assert added.ok, added.text()
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def frame_id(page: Page, name: str) -> str:
    """Return the ID of a connected Frame."""
    frames = page.request.get("/api/frames").json()["frames"]
    (found,) = [one["id"] for one in frames if one["name"] == name]
    assert isinstance(found, str)
    return found


def send_through_api(page: Page, frame: str, title: str) -> None:
    """Send a work to a Frame without the page, as another device does."""
    works = page.request.get("/api/art").json()["items"]
    (work,) = [one["id"] for one in works if one["title"] == title]
    sent = page.request.post(
        f"/api/art/{work.replace(' ', '%20')}/send",
        data={"frame": frame_id(page, frame), "mat": None},
    )
    assert sent.ok, sent.text()


def button(page: Page, name: str) -> Locator:
    """Return the visible button with exactly this name."""
    return page.get_by_role("button", name=name, exact=True).locator("visible=true")


def address(page: Page) -> Locator:
    """Return the field with the address of the TV."""
    return page.get_by_label("Address of the TV")


def name_field(page: Page) -> Locator:
    """Return the field with what the user calls the Frame."""
    return page.get_by_label("What do you call it?")


def connection(page: Page) -> Locator:
    """Return the box that tells how far the connection is."""
    return page.locator(".connection-box").locator("visible=true")


def tile(page: Page, name: str, tiles_name: str = "Your Frames") -> Locator:
    """Return a Frame in the row with all of them."""
    tiles = page.get_by_role("list", name=tiles_name).get_by_role("button")
    return tiles.filter(has_text=name)


def question_on_tv(page: Page) -> Locator:
    """Return the question in the picture of the TV."""
    return page.locator(".frame-asks")


def screen_ratio(place: Locator) -> float:
    """Return the shape of the screen of the small Frame in this place."""
    ratio: float = place.locator(".frame-screen-glass").evaluate(
        """(glass) => {
            const { width, height } = glass.getBoundingClientRect();
            return width / height;
        }"""
    )
    return ratio


def open_frames(page: Page) -> None:
    """Open the Frames in Settings."""
    page.goto("/setup", wait_until="domcontentloaded")
    open_part(page, "Your Frames")
    connection(page).wait_for()


def choice(page: Page) -> Locator:
    """Return the panel with the Frames to send to."""
    return page.get_by_role("dialog", name="Choose a Frame")


def swatch(page: Page, name: str) -> Locator:
    """Return the radio button of a mat type or color."""
    return page.get_by_role("radio", name=name, exact=True)


def fits(page: Page) -> None:
    """Check that the page is not wider than the window."""
    width = page.evaluate("document.documentElement.scrollWidth")
    assert width <= page.evaluate("window.innerWidth")


SCREENS = pytest.mark.parametrize(
    "screen",
    [DESKTOP, {"width": 390, "height": 844}, {"width": 820, "height": 1180}],
    ids=["desktop", "phone", "tablet"],
)

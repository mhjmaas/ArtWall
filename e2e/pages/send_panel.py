"""Browser test helpers for an artwork that is sent to the only Frame."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from PIL import Image
from playwright.sync_api import Browser, Locator, Page, Route

from pages.detail import label_of, opened_artwork
from pages.frames import button, swatch
from support.fake_frame import FakeFrame
from support.waiting import wait_until

SENT_MESSAGE = "Now on the Living Room Frame."


def connect(page: Page, tv: FakeFrame) -> None:
    """Connect the Frame, and show the page as it is with it."""
    added = page.request.post("/api/frames", data={"address": tv.address})
    assert added.ok, added.text()
    with page.expect_response("**/check?*"):
        page.reload(wait_until="domcontentloaded")


def open_panel(page: Page) -> None:
    """Open the choice of a mat."""
    button(page, "Send to Frame").click()
    swatch(page, "None").wait_for()


def panel(page: Page) -> Locator:
    """Return the panel with the mats, in any language."""
    return page.locator(".send-panel")


def send_and_chevron(page: Page) -> Locator:
    """Return the button beside the artwork that names one of several Frames, with the
    way to the others."""
    return page.locator(".detail-side .send-split")


def is_whole(send: Locator) -> bool:
    """Tell whether all words on a send button show."""
    whole: bool = send.locator(".send-words").evaluate(
        "(words) => words.scrollWidth <= words.clientWidth"
    )
    return whole


def wait_until_held(page: Page, held: list[Route], count: int = 1) -> None:
    """Wait until this many sends are on their way."""
    wait_until(page, lambda: len(held) >= count, f"{count} sends")


@contextmanager
def tall_artwork(
    browser: Browser, tmp_path: Path, tv: FakeFrame, **options: object
) -> Iterator[Page]:
    """Open an artwork that is three by four, with the Frame connected."""
    (tmp_path / "art").mkdir()
    Image.new("RGB", (300, 400), (190, 80, 45)).save(tmp_path / "art" / "Tall.png")
    options.setdefault("reduced_motion", "reduce")
    with opened_artwork(
        browser, tmp_path / "art", tmp_path / "data", link_title="Tall", **options
    ) as page:
        connect(page, tv)
        label_of(page).wait_for()
        yield page

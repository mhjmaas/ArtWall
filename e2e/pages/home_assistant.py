"""Browser test helpers for Artwall in its frame in Home Assistant."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Frame, Page, expect

from support.folder_walls import DESKTOP
from support.home_assistant import ENGLISH, HomeAssistant, Languages, home_assistant


@contextmanager
def opened_panel(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
    *,
    languages: Languages = ENGLISH,
    locale: str = "en-GB",
    setup_finished: bool = True,
    before: str = "",
) -> Iterator[tuple[Page, HomeAssistant]]:
    """Open Artwall from the sidebar of a fresh Home Assistant, in a browser that is in
    the language of the locale. A script can run before those of each page."""
    with home_assistant(
        art_root, data_dir, languages=languages, setup_finished=setup_finished
    ) as house:
        page = browser.new_page(viewport=screen, locale=locale)
        page.add_init_script(before)
        page.goto(f"{house.url}/lovelace", wait_until="domcontentloaded")
        page.goto(house.panel, wait_until="domcontentloaded")
        yield page, house


def inside(page: Page) -> Frame:
    """Return what the frame shows now."""
    frame = page.wait_for_selector("iframe").content_frame()
    assert frame is not None
    return frame


def expect_heading(page: Page, title: str) -> None:
    """Wait until the frame shows the page or the artwork with this heading."""
    heading = page.frame_locator("iframe").get_by_role("heading", level=1)
    expect(heading).to_have_text(title)


def expect_titles(page: Page, count: int) -> None:
    """Wait until this many works hang on the wall in the frame."""
    hung = page.frame_locator("iframe").locator("#wall [data-artwork-id]")
    expect(hung).to_have_count(count)

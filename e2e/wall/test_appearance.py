"""Browser coverage for light and dark, which the design calls daylight and evening."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, BrowserContext, Page, expect

from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import choose_appearance, menu, open_menu
from support.folder_walls import DESKTOP
from support.server import running_server
from support.waiting import next_frames

DAYLIGHT = ("rgb(185, 195, 191)", "light", "#b9c3bf")
EVENING = ("rgb(57, 66, 63)", "dark", "#39423f")
# What the wall, form controls, and the browser's own bars look like.
LOOK = """() => [
    getComputedStyle(document.querySelector('.wall-surface')).backgroundColor,
    getComputedStyle(document.documentElement).colorScheme,
    document.querySelector('meta[name="theme-color"]').content,
]"""


def expect_look(page: Page, look: tuple[str, str, str]) -> None:
    """Wait until the app is in this light."""
    page.wait_for_function(
        f"(look) => JSON.stringify(({LOOK})()) === JSON.stringify(look)", arg=look
    )


@contextmanager
def open_app(
    browser: Browser, art_root: Path, tmp_path: Path, device: str
) -> Iterator[tuple[BrowserContext, Page]]:
    """Open the wall on a device that is set to light or dark."""
    with running_server(art_root, tmp_path / "data") as base_url:
        context = browser.new_context(
            base_url=base_url, viewport=DESKTOP, color_scheme=device
        )
        page = context.new_page()
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        try:
            yield context, page
        finally:
            context.close()


def test_the_appearance_follows_the_device_until_one_is_chosen(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The device's setting counts live, then the choice, and then it again."""
    with open_app(browser, art_root, tmp_path, "dark") as (_, page):
        expect_look(page, EVENING)
        page.emulate_media(color_scheme="light")
        expect_look(page, DAYLIGHT)

        open_menu(page)
        expect(menu(page).get_by_role("radio", name="Auto")).to_be_checked()
        choose_appearance(page, "Dark")
        expect_look(page, EVENING)
        choose_appearance(page, "Light")
        expect_look(page, DAYLIGHT)
        page.emulate_media(color_scheme="dark")
        next_frames(page)
        assert tuple(page.evaluate(LOOK)) == DAYLIGHT

        choose_appearance(page, "Auto")
        expect_look(page, EVENING)


@pytest.mark.parametrize(
    ("device", "choice", "look"),
    [("light", "Dark", EVENING), ("dark", "Light", DAYLIGHT)],
)
def test_choice_is_there_before_the_app_starts(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    device: str,
    choice: str,
    look: tuple[str, str, str],
) -> None:
    """A later visit has the chosen light before any of the app's code runs."""
    with open_app(browser, art_root, tmp_path, device) as (context, page):
        open_menu(page)
        choose_appearance(page, choice)
        expect_look(page, look)
        page.close()

        early = context.new_page()
        early.route("**/assets/*.js", lambda route: route.abort())
        early.goto("/", wait_until="load")
        body = early.evaluate("getComputedStyle(document.body).backgroundColor")
        theme = early.locator("meta[name='theme-color']").get_attribute("content")
        assert (body, theme) == (look[0], look[2])

        later = context.new_page()
        later.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(later)
        artwork_link(later, "Sunset One").click()
        later.get_by_role("heading", level=1, name="Sunset One").wait_for()
        expect_look(later, look)


def test_evening_leaves_the_artwork_as_it_is(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Both lights show the same pixels inside the frame, also where it is clear."""
    Image.new("RGBA", (32, 24), (190, 80, 45, 90)).save(art_root / "Clear.png")
    with open_app(browser, art_root, tmp_path, "light") as (_, page):
        page.emulate_media(reduced_motion="reduce")
        artwork = artwork_link(page, "Clear")
        artwork.locator("[data-picture='loaded']").wait_for()
        opening = artwork.locator(".picture-opening")
        daylight = opening.screenshot()
        open_menu(page)
        choose_appearance(page, "Dark")
        expect_look(page, EVENING)
        page.keyboard.press("Escape")
        page.mouse.move(5, 5)
        assert opening.screenshot() == daylight


def test_the_choice_of_an_older_visit_still_counts(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Artwall kept it under these words when the choices had other names."""
    with open_app(browser, art_root, tmp_path, "light") as (_, page):
        for kept, name, look in (
            ("evening", "Dark", EVENING),
            ("daylight", "Light", DAYLIGHT),
        ):
            page.evaluate(
                "(kept) => localStorage.setItem('artwall-lights', kept)", kept
            )
            page.reload(wait_until="domcontentloaded")
            wait_for_artwork(page)
            expect_look(page, look)
            open_menu(page)
            expect(menu(page).get_by_role("radio", name=name)).to_be_checked()

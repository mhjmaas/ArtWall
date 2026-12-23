"""The wall as a user sees it: its artworks by their titles."""

from __future__ import annotations

import re

from playwright.sync_api import Locator, Page


def artwork_link(page: Page, title: str) -> Locator:
    """Find an artwork on the wall by its title."""
    return page.locator("#wall").get_by_role(
        "link", name=re.compile(f"^{re.escape(title)}, ")
    )


def artwork_at(page: Page, place: int) -> Locator:
    """Find what hangs at a place on the wall, counted from 0."""
    return page.locator(f'#wall [data-place="{place}"]')


def hanging_label(page: Page) -> Locator:
    """Return the label under the artwork that is pointed at."""
    return page.locator(".hanging-label")


def wait_for_every_artwork(page: Page) -> None:
    """Wait until no place near the screen is empty."""
    page.wait_for_function("!document.querySelector('[data-empty-place]')")


def wall_notice(page: Page) -> Locator:
    """Return the small label by the ledge about scans and errors."""
    return page.locator(".wall-notice")


def first_heading(page: Page) -> Locator:
    """Return the name of the first section near the screen."""
    return page.locator("#wall").get_by_role("heading", level=2).first


def wait_for_artwork(page: Page) -> None:
    """Wait until artwork hangs on the wall."""
    page.wait_for_selector("#wall [data-artwork-id]")


def wait_for_titles(page: Page, titles: list[str]) -> None:
    """Wait until exactly these titles hang on the wall, in reading order."""
    page.wait_for_function(
        """(expected) => {
            const titles = [...document.querySelectorAll('#wall [data-artwork-id]')]
                .map((link) => link.getAttribute('aria-label').replace(/, [^,]*$/, ''));
            return JSON.stringify(titles) === JSON.stringify(expected);
        }""",
        arg=titles,
    )


def painted_logo(page: Page) -> Locator:
    """Return the logo that is painted at the start of the wall."""
    return page.locator("#wall").get_by_role("img", name="Artwall", exact=True)


def ledge_logo(page: Page) -> Locator:
    """Return the logo on the ledge, which leads back to the start of the wall."""
    return page.locator(".ledge-logo")

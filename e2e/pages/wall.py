"""The wall as a user sees it: its artworks by their titles."""

from __future__ import annotations

import re

from playwright.sync_api import Locator, Page


def artwork_link(page: Page, title: str) -> Locator:
    """Find an artwork on the wall by its title."""
    return page.locator("#wall").get_by_role(
        "link", name=re.compile(f"^{re.escape(title)}, ")
    )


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

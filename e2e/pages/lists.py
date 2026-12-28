"""Browser test helpers for the styles, tags, and collections in Settings."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page

from pages.setup import open_part, opened_setup
from support.folder_walls import DESKTOP

PANEL = "Styles, tags and collections"


@contextmanager
def opened_lists(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open the lists in Settings of a fresh server, with the styles first."""
    with opened_setup(browser, art_root, data_dir, screen) as page:
        open_part(page, PANEL)
        names(page, "Styles").wait_for()
        yield page


def show(page: Page, list_name: str) -> None:
    """Show one of the lists: Styles, Tags, or Collections."""
    page.get_by_role("group", name="Lists").get_by_role(
        "button", name=list_name, exact=True
    ).click()


def names(page: Page, list_name: str) -> Locator:
    """Return the names of the list that is shown."""
    return page.get_by_role("list", name=list_name)


def name_of(page: Page, list_name: str, name: str) -> Locator:
    """Return the button of one name in a list."""
    return (
        names(page, list_name)
        .get_by_role("button")
        .filter(has=page.get_by_text(name, exact=True))
    )


def lines_below(entries: Locator) -> Locator:
    """Return the small lines below the names of entries."""
    return entries.locator("small")


def list_tab(page: Page, name: str | re.Pattern[str]) -> Locator:
    """Return the button of a list, whatever the language of the page."""
    return page.locator(".lists-tabs").get_by_role("button", name=name, exact=True)


def emptied_note(page: Page) -> Locator:
    """Return what stands under an emptied text that another language still has."""
    return page.locator(".list-emptied")


def field(page: Page, name: str) -> Locator:
    """Return a field of the entry that is chosen: Name or What belongs here."""
    return page.get_by_role("textbox", name=name, exact=True)


def switch(page: Page) -> Locator:
    """Return whether the Curator may use the entry that is chosen."""
    return page.get_by_role("switch", name="The Curator may use it")


def question(page: Page) -> Locator:
    """Return the question that is asked before something changes for good."""
    return page.get_by_role("alertdialog")


def entries(page: Page, list_name: str) -> dict[str, dict[str, Any]]:
    """Return what the server has in a list, by name."""
    found = page.request.get("/api/lists").json()[list_name.lower()]
    return {one["name"]: one for one in found}


def suggested_in(page: Page, language: str) -> Locator:
    """Return what the Curator suggests for the lists that is marked, for a screen
    reader, as in another language than the page."""
    return page.locator(f".proposal-suggestions [lang={language}]")

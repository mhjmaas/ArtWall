"""Browser test helpers for the styles, tags, and collections in Artwall setup."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page

from pages.setup import opened_setup
from support.folder_walls import DESKTOP

PANEL = "Styles, tags and collections"


@contextmanager
def opened_lists(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open the lists in Artwall setup of a fresh server, with the styles first."""
    with opened_setup(browser, art_root, data_dir, screen) as page:
        page.get_by_role("navigation", name="Artwall setup").get_by_role(
            "button", name=PANEL
        ).click()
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

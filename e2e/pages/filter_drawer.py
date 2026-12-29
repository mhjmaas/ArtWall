"""Browser test helpers for the filter drawer."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page

from pages.wall import wait_for_artwork
from support.folder_walls import DESKTOP, fill_folders
from support.server import running_server


def drawer(page: Page) -> Locator:
    """Return the filter drawer."""
    return page.get_by_role("region", name="Artwork filters")


def open_filters(page: Page) -> Locator:
    """Open the drawer above the ledge, once its options are there."""
    page.get_by_role("button", name=re.compile("^Filters")).click()
    page.get_by_role("tab", name="Collections").wait_for()
    return drawer(page)


def open_tab(page: Page, name: str) -> None:
    """Open a tab of the drawer, leaving the keyboard alone when it is open."""
    tab = page.get_by_role("tab", name=name)
    if tab.get_attribute("aria-selected") != "true":
        tab.click()


def close_filters(page: Page) -> None:
    """Close the drawer with the button that counts the matches."""
    show(page).click()
    drawer(page).wait_for(state="detached")


def show(page: Page) -> Locator:
    """Return the button that counts the matches and closes the drawer."""
    return page.get_by_role("button", name=re.compile(r"^Show [\d,]+ works?$"))


def collection(page: Page, name: str, *, saved: bool = False) -> Locator:
    """Find the checkbox of a collection."""
    open_tab(page, "Collections")
    suffix = ", saved search" if saved else ""
    return page.get_by_role("list", name="Collections").get_by_role(
        "checkbox", name=f"{name}{suffix}", exact=True
    )


def favorites(page: Page) -> Locator:
    """Find the checkbox of the favorites, above the collections."""
    open_tab(page, "Collections")
    return page.get_by_role("checkbox", name="Favorites only", exact=True)


def folder(page: Page, path: str) -> Locator:
    """Find the checkbox of a folder, opening the folders around it."""
    open_tab(page, "Folders")
    *around, name = path.split("/")
    for parent in around:
        button = page.get_by_role("button", name=f"Open {parent}", exact=True)
        if button.get_attribute("aria-expanded") != "true":
            button.click()
    inside = around[-1] if around else "Art root"
    return page.get_by_role("list", name=f"Folders in {inside}").get_by_role(
        "checkbox", name=name, exact=True
    )


@contextmanager
def open_library(
    browser: Browser,
    tmp_path: Path,
    folders: dict[str, int],
    screen: dict[str, int] = DESKTOP,
    path: str = "/",
    **options: object,
) -> Iterator[Page]:
    """Open the wall of a library after its sidecars were written."""
    fill_folders(tmp_path / "art", folders)
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=screen, reduced_motion="reduce", **options
        )
        page.request.post("/api/rescan")
        page.goto(path, wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def option_names(page: Page, list_name: str) -> list[str]:
    """Return the options that are on the page, in order."""
    names: list[str] = page.get_by_role("list", name=list_name).evaluate(
        "(list) => [...list.querySelectorAll('input')].map((one) => one.ariaLabel)"
    )
    return names


def named_option(page: Page, kind: str, name: str) -> Locator:
    """Find the checkbox of an artist, a period, or a tag."""
    open_tab(page, kind)
    return page.get_by_role("list", name=kind).get_by_role(
        "checkbox", name=name, exact=True
    )


def line_below(options: Locator) -> Locator:
    """Return the small line below the names of options."""
    return options.locator(".line-below")


def count_of(option: Locator) -> Locator:
    """Return the number of works of an option."""
    return option.locator(".option-count")


def matches(page: Page, kind: str) -> list[str]:
    """Return what the Matches tab lists of a kind, in order."""
    return [name for name, _ in matched_names(page, kind)]


def matched_names(page: Page, kind: str) -> list[tuple[str, str | None]]:
    """Return what the Matches tab lists of a kind, in order, each with the name in
    another language that stands below it, if one does."""
    found: list[list[str | None]] = (
        page.locator(".match-column")
        .filter(has=page.get_by_role("heading", name=kind, exact=True))
        .locator(".match-rows > .option")
        .evaluate_all(
            """(rows) => rows.map((row) => {
                const target = row.querySelector("input, a");
                const below = row.querySelector(".line-below");
                return [target.ariaLabel ?? target.title, below?.textContent ?? null];
            })"""
        )
    )
    return [(name or "", below) for name, below in found]

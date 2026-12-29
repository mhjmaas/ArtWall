"""Browser test helpers for the metadata sources in Settings."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Frame, Locator, Page, expect

from pages.edit_form import text
from pages.setup import title
from support.fake_source import Museum
from support.folder_walls import DESKTOP
from support.server import NOWHERE, running_server

OVERVIEW = "Where details come from"
CHICAGO = "Art Institute of Chicago"
WIKIDATA = "Wikidata"
CLEVELAND = "Cleveland Museum of Art"
RIJKSMUSEUM = "Rijksmuseum"
# The museums and open collections of a fresh server, in search order.
STARTING = [WIKIDATA, CHICAGO, "The Met", CLEVELAND, RIJKSMUSEUM]
ADD = "Add a source"
READING = "How Artwall reads it"
LIMITS = "How often Artwall asks"
REMOVE = "Remove this source"


@contextmanager
def opened_sources(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    screen: dict[str, int] = DESKTOP,
    wikidata: str = NOWHERE,
    **options: Any,
) -> Iterator[Page]:
    """Open the sources of a fresh server at their own address."""
    with running_server(art_root, tmp_path / "data", wikidata) as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen, **options)
        page.goto("/sources", wait_until="domcontentloaded")
        row(page, WIKIDATA).wait_for()
        yield page


def group(page: Page, name: str) -> Locator:
    """Return the entries under one of the headings."""
    return page.get_by_role("list", name=name, exact=True)


def names(page: Page, of: str = "Museums and open collections") -> Locator:
    """Return the names of the entries under a heading."""
    return group(page, of).locator("b")


def row(page: Page | Frame, name: str) -> Locator:
    """Return the button that opens a source, or what else has an entry."""
    return page.get_by_role("listitem").get_by_role("button", name=name, exact=True)


def entry(page: Page, name: str) -> Locator:
    """Return all of an entry, with its line and its switch."""
    opens = page.get_by_role("button", name=name, exact=True)
    return page.get_by_role("listitem").filter(has=opens).last


def switch(page: Page, name: str) -> Locator:
    """Return the switch of a source."""
    return page.get_by_role("switch", name=f"Use {name}")


def open_source(page: Page, name: str) -> None:
    """Open a source from the overview."""
    row(page, name).click()
    expect(title(page)).to_have_text(name)


def fold(page: Page, name: str) -> Locator:
    """Return the button that shows or hides some of the settings."""
    return page.get_by_role("button", name=name, exact=True)


def open_reading(page: Page, name: str) -> None:
    """Open a source with the fields for how Artwall reads it."""
    open_source(page, name)
    fold(page, READING).click()
    text(page, "Search address").wait_for()


def fill_in(page: Page, museum: Museum, name: str = "Museum") -> None:
    """Fill in a source that the fake museum answers."""
    text(page, "Name").fill(name)
    text(page, "Search address").fill(f"{museum.base}/search?q={{query}}")
    text(page, "Results are listed in").fill("data")
    text(page, "Title").fill("title")
    text(page, "Artist").fill("artist_title")
    text(page, "Year").fill("date_start")


def add_source(page: Page, museum: Museum, name: str = "Museum") -> None:
    """Add a source from the overview, which then shows it."""
    row(page, ADD).click()
    fill_in(page, museum, name)
    page.get_by_role("button", name="Add source").click()
    expect(title(page)).to_have_text(OVERVIEW)


def report(page: Page) -> Locator:
    """Return the words about the last test."""
    return page.locator(".source-report")


def receivers(page: Page) -> Locator:
    """Return the words about who receives the contact address."""
    return page.locator(".source-receivers")


def problems(page: Page) -> Locator:
    """Return what was not accepted, under the fields."""
    return page.locator(".edit-problem")


def stored_source(page: Page, name: str) -> dict[str, Any]:
    """Return a source as the server has it."""
    sources = page.request.get("/api/sources").json()["sources"]
    [found] = [one for one in sources if one["name"] == name]
    assert isinstance(found, dict)
    return found


def about(page: Page) -> Locator:
    """Return the words about the source that is open."""
    return page.locator(".source-about")

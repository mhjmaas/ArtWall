"""Browser test helpers for looking up an artwork while editing it."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page, expect

from pages.detail import opened_artwork
from pages.edit_form import button, open_form
from support.fake_source import Museum
from support.folder_walls import DESKTOP
from support.museum_pictures import settings_with_pictures


def use_sources(page: Page, museum: Museum, **paths: str) -> None:
    """Replace every source, so that no real one is ever asked."""
    for source in page.request.get("/api/sources").json()["sources"]:
        assert page.request.delete(f"/api/sources/{source['id']}").ok
    for name, path in paths.items():
        settings = settings_with_pictures(
            museum, name=name, search_address=f"{museum.base}{path}?q={{query}}"
        )
        assert page.request.post("/api/sources", data=settings).ok


@contextmanager
def opened_lookup_form(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int] = DESKTOP,
    sources: dict[str, str] | None = None,
    edit: str = "Edit",
    **options: Any,
) -> Iterator[Page]:
    """Open the form of Sunset One, with only fake sources to look it up in."""
    options = {"viewport": screen, "reduced_motion": "reduce", **options}
    with opened_artwork(browser, art_root, tmp_path / "data", **options) as page:
        use_sources(
            page, museum, **({"Museum": "/search"} if sources is None else sources)
        )
        open_form(page, edit)
        assert museum.requests == []
        yield page


def searches(museum: Museum) -> list[str]:
    """Return the words of every search that the museum got, at any address."""
    return [one["query"]["q"][0] for one in museum.requests if one["query"]]


def panel(page: Page) -> Locator:
    """Return the panel with the results."""
    return page.get_by_role("region", name="Look it up")


def status(page: Page) -> Locator:
    """Return the words about the search."""
    return page.locator(".lookup-status")


def result(page: Page, title: str) -> Locator:
    """Return the button that picks a result."""
    return panel(page).get_by_role("button", name=title)


def words(page: Page) -> Locator:
    """Return the field with the words to search for."""
    return page.get_by_role("searchbox", name="Words to search for")


def look_up_bedroom(page: Page) -> None:
    """Open the lookup, and pick the work that the museum has."""
    button(page, "Look it up").click()
    result(page, "The Bedroom").click()
    expect(page.locator(".fill-box")).to_contain_text("Museum has")

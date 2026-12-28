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
from support.fake_wikidata import Wikidata
from support.folder_walls import DESKTOP
from support.museum_pictures import settings_with_pictures
from support.server import NOWHERE


def use_sources(
    page: Page, museum: Museum, with_wikidata: bool = False, **paths: str
) -> None:
    """Replace every source, so that no real one is ever asked. Wikidata stays,
    switched off unless asked for, and the server has it on this computer. A museum
    that Artwall starts with stays too when its name is given, and asks the fake one."""
    stays = {}
    for source in page.request.get("/api/sources").json()["sources"]:
        if source["built_in"]:
            switched = {"enabled": with_wikidata and source["id"] == "wikidata"}
            address = f"/api/sources/{source['id']}/enabled"
            assert page.request.put(address, data=switched).ok
        elif source["name"] in paths:
            stays[source["name"]] = f"/api/sources/{source['id']}"
        else:
            assert page.request.delete(f"/api/sources/{source['id']}").ok
    for name, path in paths.items():
        settings = settings_with_pictures(
            museum,
            name=name,
            search_address=f"{museum.base}{path}?q={{query}}",
            # So many that no test waits for them.
            per_minute=6_000,
        )
        if name in stays:
            assert page.request.put(stays[name], data=settings).ok
        else:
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
    wikidata: Wikidata | None = None,
    **options: Any,
) -> Iterator[Page]:
    """Open the form of Sunset One, with only fake sources to look it up in."""
    options = {"viewport": screen, "reduced_motion": "reduce", **options}
    data_dir = tmp_path / "data"
    at = wikidata.base if wikidata else NOWHERE
    with opened_artwork(browser, art_root, data_dir, wikidata=at, **options) as page:
        use_sources(
            page,
            museum,
            with_wikidata=wikidata is not None,
            **({"Museum": "/search"} if sources is None else sources),
        )
        open_form(page, edit)
        assert museum.requests == []
        yield page


def searches(museum: Museum) -> list[str]:
    """Return the words of every search that the museum got, at any address."""
    return [one["query"]["q"][0] for one in museum.requests if one["query"]]


def panel(page: Page, name: str = "Look it up") -> Locator:
    """Return the panel with the results."""
    return page.get_by_role("region", name=name)


def status(page: Page) -> Locator:
    """Return the words about the search."""
    return page.locator(".lookup-status")


def result(page: Page, title: str, panel_name: str = "Look it up") -> Locator:
    """Return the button that picks a result, with its title at the start."""
    return panel(page, panel_name).get_by_role("button", name=title)


def result_rows(page: Page) -> Locator:
    """Return the results of every source, in the order of the sources."""
    return page.locator(".result-row")


def fill_box(page: Page) -> Locator:
    """Return what tells how the chosen result differs from the form."""
    return page.locator(".fill-box")


def words(page: Page, name: str = "Words to search for") -> Locator:
    """Return the field with the words to search for."""
    return page.get_by_role("searchbox", name=name)


def searched_line(page: Page) -> Locator:
    """Return what tells which sources were searched with a title in another
    language."""
    return page.locator(".lookup-searched")


def found_value(page: Page, use: str) -> Locator:
    """Return what was found for a field, by the name of the button that uses it."""
    row = page.locator(".found-value").filter(
        has=page.get_by_role("button", name=use, exact=True)
    )
    return row.locator(".found-text")


def filled_from(page: Page, undo: str) -> Locator:
    """Return what tells where a value was filled in from, by the name of the button
    that takes it out again."""
    row = page.locator(".found-from").filter(
        has=page.get_by_role("button", name=undo, exact=True)
    )
    return row.locator(".found-source")


def look_up_bedroom(page: Page) -> None:
    """Open the lookup, and pick the work that the museum has."""
    button(page, "Look it up").click()
    result(page, "The Bedroom").click()
    expect(page.locator(".fill-box")).to_contain_text("Museum has")


def filled_flashes(page: Page) -> Locator:
    """Return what lights up over the fields that were just filled in."""
    return page.locator(".found-flash")


def outcome(page: Page) -> Locator:
    """Return what tells how many fields were filled in."""
    return page.locator(".fill-outcome")


def lookup_problem(page: Page) -> Locator:
    """Return what tells which source could not be searched, and why."""
    return page.locator(".lookup-problem")

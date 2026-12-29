"""An artwork's page as a user sees it, opened from the wall."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page

from pages.wall import artwork_link, wait_for_artwork
from support.server import NOWHERE, running_server


@contextmanager
def opened_artwork(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    link_title: str = "Sunset One",
    wikidata: str = NOWHERE,
    wikiart: str = NOWHERE,
    **options: object,
) -> Iterator[Page]:
    """Open an artwork of a fresh server from the wall, with Wikidata and WikiArt
    at their addresses."""
    options.setdefault("viewport", {"width": 1440, "height": 900})
    with running_server(art_root, data_dir, wikidata, wikiart=wikiart) as base_url:
        page = browser.new_page(base_url=base_url, **options)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        artwork_link(page, link_title).click()
        page.get_by_role("heading", level=1, name=link_title).wait_for()
        wait_for_details(page)
        yield page


def wait_for_details(page: Page) -> None:
    """Wait until everything about the artwork is on its label."""
    page.locator(".detail-label[aria-busy='false']").wait_for()


def label_of(page: Page) -> Locator:
    """Return the museum label, in any language."""
    names = re.compile("^(Artwork label|Bordje bij het werk)$")
    return page.get_by_role("region", name=names)


def middle_of_picture(page: Page) -> float:
    """Return how far down the window the middle of the artwork hangs."""
    picture = page.locator(".detail-picture").bounding_box()
    assert picture is not None
    return picture["y"] + picture["height"] / 2


def position_of(page: Page) -> Locator:
    """Return where the artwork is among the works of the wall, on the ledge."""
    return page.locator(".detail-position")


def step_button(page: Page, side: str) -> Locator:
    """Return the button to the artwork before or after this one, with "previous" or
    "next" as its side, by its name in either language."""
    name = {
        "previous": "Previous artwork|Vorig werk",
        "next": "Next artwork|Volgend werk",
    }
    return page.get_by_role("button", name=re.compile(f"^({name[side]})$"))


def edit_button(page: Page) -> Locator:
    """Return the button on the label that opens the form, in any language."""
    return page.locator(".label-edit")

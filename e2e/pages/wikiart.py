"""Browser test helpers for the user's keys of WikiArt, on the page with the sources
and in the first-time setup."""

from __future__ import annotations

import re

from playwright.sync_api import Locator, Page

from support.fake_wikiart import ACCESS, SECRET


def codes(page: Page) -> tuple[Locator, Locator]:
    """Return the fields for the two keys."""
    return (
        page.get_by_label("Access code", exact=True),
        page.get_by_label("Secret code", exact=True),
    )


def enter_keys(page: Page, access: str = ACCESS, secret: str = SECRET) -> None:
    """Enter both keys, and leave the last field."""
    first, second = codes(page)
    first.fill(access)
    second.fill(secret)
    second.press("Enter")


def keys_box(page: Page) -> Locator:
    """Return what tells how it is with the keys."""
    return page.locator(".connection-box")


def wikiart_row(page: Page) -> Locator:
    """Return the button that opens WikiArt among the sources."""
    return page.get_by_role("button", name=re.compile("^WikiArt (Needs|Uses)"))


def wikiart_switch(page: Page) -> Locator:
    """Return the switch of WikiArt."""
    return page.get_by_role("switch", name="Use WikiArt")


def store_keys(page: Page) -> None:
    """Give the server the keys through the API."""
    stored = page.request.put(
        "/api/sources/wikiart/codes",
        data={"access_code": ACCESS, "secret_code": SECRET},
    )
    assert stored.ok and stored.json()["result"] == "accepted", stored.text()

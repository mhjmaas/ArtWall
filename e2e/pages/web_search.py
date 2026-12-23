"""Browser test helpers for web search, among the metadata sources and in the first-time
setup."""

from __future__ import annotations

from playwright.sync_api import Locator, Page

from pages.sources import entry, row
from support.fake_tavily import KEY


def web_row(page: Page) -> Locator:
    """Return the button that opens web search among the sources."""
    return row(page, "Web search")


def web_entry(page: Page) -> Locator:
    """Return all that the overview of the sources tells about web search."""
    return entry(page, "Web search")


def web_switch(page: Page) -> Locator:
    """Return the switch of web search."""
    return page.get_by_role("switch", name="Use web search")


def service(page: Page, name: str) -> Locator:
    """Return the choice of a service: Tavily, or Your own SearXNG."""
    return page.get_by_role("radio", name=name, exact=True)


def key_field(page: Page) -> Locator:
    """Return the field for the key of Tavily."""
    return page.get_by_label("API key", exact=True)


def address_field(page: Page) -> Locator:
    """Return the field for the address of a SearXNG."""
    return page.get_by_label("Address", exact=True)


def web_box(page: Page) -> Locator:
    """Return what tells how it is with the key or the address."""
    return page.locator(".web-connection .connection-box")


def store_web_key(page: Page) -> None:
    """Give the server the key through the API."""
    stored = page.request.put(
        "/api/web-search/connection", data={"engine": "tavily", "credential": KEY}
    )
    assert stored.ok and stored.json()["result"] == "accepted", stored.text()


def web_settings(page: Page) -> dict[str, object]:
    """Return the settings as they are stored."""
    found: dict[str, object] = page.request.get("/api/web-search").json()
    return found


def web_choice(page: Page) -> Locator:
    """Return web search in the step of the first-time setup, where it comes last."""
    return page.get_by_role("list", name="Sources").locator("> li").last

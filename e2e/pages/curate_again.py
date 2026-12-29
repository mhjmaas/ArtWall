"""Browser test helpers for curating a selection or everything again."""

from __future__ import annotations

import re
from typing import Any

from playwright.sync_api import Locator, Page


def panel(page: Page) -> Locator:
    """Return the panel that asks what the Curator is to look at."""
    return page.get_by_role("dialog", name=re.compile("Curate works|Werken cureren"))


def curate_these(menu: Locator) -> Locator:
    """Return the button of the menu that opens the panel for the works on the wall, in
    either language."""
    words = re.compile("^(Curate th(is|ese)|(Dit|Deze) .*cureren$)")
    return menu.get_by_role("button", name=words)


def translate_offer(page: Page) -> Locator:
    """Return the link that has the Curator only translate the works, in either
    language."""
    words = re.compile("^(Only translate (them|it)|Alleen vertalen)$")
    return panel(page).get_by_role("button", name=words)


def waiting(page: Page) -> int:
    """Return how many works wait in the Curator's queue."""
    status: dict[str, Any] = page.request.get("/api/curator/queue").json()
    return int(status["counts"]["waiting"])


def check(page: Page, artwork_title: str) -> None:
    """Fill in a title for the work with this title, as a user, which checks it."""
    items = page.request.get("/api/art", params={"limit": 100}).json()["items"]
    [artwork_id] = [item["id"] for item in items if item["title"] == artwork_title]
    edited = page.request.patch(
        f"/api/art/{artwork_id}", data={"title": f"{artwork_title}, checked"}
    )
    assert edited.ok, edited.text()

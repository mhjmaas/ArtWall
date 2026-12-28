"""Browser test helpers for the Curator's suggestion of the lists in Settings."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page

from pages.lists import PANEL, names
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.fake_model import FakeModel, open_model
from support.folder_walls import DESKTOP
from support.server import running_server

ASK = "Ask the Curator for suggestions"

# The tool calls of a model that looks into the folder with most of the art, and
# then proposes the lists.
LOOK = [("find_art", {"folders": ["Albums"]})]
PROPOSE = [
    (
        "propose_lists",
        {
            "styles": [
                {"name": "Impressionism", "reason": "From the folder Albums, 2 works"},
                {
                    "name": "Tonalism",
                    "what_belongs_here": "Soft, misty landscapes.",
                    "reason": "Misty sunsets in Albums",
                },
            ],
            "tags": [{"name": "evening", "reason": "Sunsets in Albums"}],
            "collections": [
                {
                    "name": "Warm evenings",
                    "what_belongs_here": "Calm scenes at dusk.",
                    "reason": "Sunsets across 2 folders",
                    "folders": ["Albums", "Albums/Nested"],
                }
            ],
        },
    )
]


@contextmanager
def lists_with_a_model(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
    **model: Any,
) -> Iterator[tuple[Page, FakeModel]]:
    """Open the lists in Settings of a fresh server, whose Curator has a model
    that follows a script, and whose Albums hold art."""
    abilities = {"script": [LOOK, PROPOSE], **model}
    with (
        open_model(**abilities) as fake,
        running_server(art_root, data_dir) as base_url,
    ):
        page = browser.new_page(base_url=base_url, viewport=screen)
        marked = page.request.put(
            "/api/folders/mark", data={"folder": "Albums", "kind": "art"}
        )
        assert marked.ok, marked.text()
        connected = page.request.put(
            "/api/curator/model", data={"address": fake.address, "model": fake.name}
        )
        assert connected.ok, connected.text()
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page).get_by_role("link", name="Settings").click()
        page.get_by_role("navigation", name="Settings").get_by_role(
            "button", name=PANEL
        ).click()
        names(page, "Styles").wait_for()
        try:
            yield page, fake
        finally:
            fake.gate.set()


def suggested(page: Page) -> Locator:
    """Return the entries of the suggestion that the tab shows."""
    return page.get_by_role("list", name="Suggested entries").get_by_role("listitem")


def row(page: Page, name: str) -> Locator:
    """Return one entry of the suggestion."""
    return suggested(page).filter(has=page.get_by_text(name, exact=True))


def show_suggested(page: Page, list_name: str) -> None:
    """Show one list of the suggestion: Styles, Tags, or Collections."""
    page.get_by_role("group", name="Suggested lists").get_by_role(
        "button", name=list_name
    ).click()


def left_out(page: Page, language: str) -> Locator:
    """Return the starter entries that the suggestion leaves out, when they are marked
    as in this language."""
    return page.locator(f".proposal-left [lang={language}]")
